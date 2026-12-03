"""Scripted gaze for image-only three-column pressure forms."""
import hashlib
import re
import secrets
from collections import Counter
from xml.etree import ElementTree as ET

import fitz
import numpy as np
from PIL import Image, ImageOps
from blind_lookup import render, words
from revision_trial import rapid_read
from run import Context, open_region, seal_region


def spans(mask, gap):
    indices = np.flatnonzero(mask)
    if not len(indices):
        return []
    return [(int(group[0]), int(group[-1])+1)
            for group in np.split(indices, np.flatnonzero(np.diff(indices)>gap)+1)]


def prepare_map(path):
    raw = path.read_bytes()
    regions = {}
    root = ET.Element("svg")
    with fitz.open(stream=raw,filetype="pdf") as pdf:
        for page in pdf:
            image = render(page)
            ink = np.asarray(image)<245
            rows = spans(ink.any(axis=1), 4)
            if len(rows)<3:
                continue
            columns = spans(ink[rows[1][0]:].any(axis=0), 50)
            if len(columns)!=3:
                continue
            for top,bottom in rows[2:]:
                box = (columns[0][0],top,columns[-1][1],bottom)
                handle = secrets.token_hex(8)
                regions[handle] = (page.number,image,rows,columns,box)
                ET.SubElement(root,"rect",id=handle,page=str(page.number),x=str(box[0]),y=str(top),
                              width=str(box[2]-box[0]),height=str(bottom-top))
    return ET.tostring(root,encoding="unicode"), (hashlib.sha256(raw).hexdigest(),regions)


def sheet_read(crops):
    # Keep line identity by vertical coordinate even if OCR skips a crop.
    if not crops:
        return []
    sheet = Image.new("L",(max(c.width for c in crops)+24,48*len(crops)),255)
    for i,crop in enumerate(crops):
        if crop.height>42:
            raise ValueError("Unexpected form row height")
        sheet.paste(crop,(12,i*48+8))
    lines = [[] for _ in crops]
    for word in words("scan",sheet):
        lines[int((word[2]+word[4])/2)//48].append(word[0])
    return [" ".join(line) for line in lines]


def focus(crop, scale):
    # Trim only pure white margins. Never pull pixels from neighboring fields.
    box = ImageOps.invert(crop).getbbox()
    if box is None:
        return None
    ink = crop.crop(box)
    enlarged = ink.resize((ink.width*scale, ink.height*scale), Image.Resampling.LANCZOS)
    return ImageOps.expand(enlarged, 8, fill=255)


def local_reader(api):
    # Identical crops within this document share recognition, never permissions.
    cache = {}

    def recognize(crops, scale=2):
        lines = []
        for crop in crops:
            image = focus(crop, scale)
            if image is None:
                lines.append("")
                continue
            key = (image.size, image.tobytes())
            if key not in cache:
                api.SetImage(image)
                cache[key] = api.GetUTF8Text().strip()
            lines.append(cache[key])
        return lines
    return recognize


def extract(state, points, engine, grants, api=None):
    recognize = local_reader(api) if api is not None else sheet_read
    digest,regions = state
    selected = []
    for handle,page,x,y in points:
        index,image,rows,columns,box = regions[handle]
        if page!=index or not (box[0]<=x<box[2] and box[1]<=y<box[3]):
            raise ValueError("Gaze outside mapped region")
        selected.append(regions[handle])
    headers = {}
    for index,image,rows,columns,_ in selected:
        if index not in headers:
            headers[index] = [image.crop((0,rows[0][0],image.width,rows[0][1]))]
            headers[index].extend(image.crop((a,rows[1][0],b,rows[1][1])) for a,b in columns)
    header_crops = [crop for group in headers.values() for crop in group]
    lines = iter(recognize(header_crops, scale=3) if api is not None else recognize(header_crops))
    lookup = {}
    for index in headers:
        title = re.fullmatch(r"Document (\w+) Revision *(\w+)",next(lines))
        labels = [next(lines) for _ in range(3)]
        if title and sorted(labels)==["Pressure","Private","Station"]:
            lookup[index] = (title.groups(),labels)
    revisions = Counter(identity for identity, _ in lookup.values())
    pending = []
    for index,image,rows,columns,box in selected:
        if index not in lookup:
            continue
        identity,labels = lookup[index]
        if revisions[identity] != 1:
            continue
        def bounds(name):
            left,right = columns[labels.index(name)]
            return left,box[1],right,box[3]
        rect = bounds("Pressure")
        pending.append((index,identity,rect,image.crop(bounds("Station")),image.crop(rect)))
    lines = iter(recognize([crop for item in pending for crop in item[-2:]]))
    candidates = []
    counts = Counter()
    for index,identity,rect,station_crop,pressure in pending:
        station,reading = next(lines),next(lines)
        request = (*identity,station)
        counts[request] += 1
        if request not in grants:
            continue
        first = reading.replace(" ", "")
        check = rapid_read(engine, ImageOps.expand(pressure, 4, fill=255)).replace(" ", "")
        if api is not None and first != check:
            zoom = focus(pressure, 3)
            if zoom is None:
                continue
            retry = recognize([pressure], scale=3)[0].replace(" ", "")
            independent = rapid_read(engine, zoom).replace(" ", "")
            if retry != independent or retry not in (first, check):
                continue
            first = check = retry
        match = re.fullmatch(r"(-?\d+\.\d{2})(k?Pa)", first)
        if not match or first != check:
            continue
        value, unit = match.groups()
        candidates.append((request,index,rect,value,unit))
    fields = []
    for request,index,rect,value,unit in candidates:
        if counts[request]!=1:
            continue
        doc,revision,station = request
        ctx = Context(digest,1,secrets.token_hex(16),index,rect)
        payload = dict(doc=doc,revision=revision,station=station,value=value,unit=unit,page=index)
        key = secrets.token_bytes(32)
        fields.append(open_region(key,ctx,seal_region(key,ctx,payload)))
    return fields
