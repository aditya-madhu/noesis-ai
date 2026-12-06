"""Conservative geometric reading order for native PDF text cells."""
from statistics import median


def transcript(cells):
    lines = []
    for cell in cells:
        box = cell.rect.to_bounding_box()
        if cell.text.strip():
            top = box.t if box.coord_origin.value == "TOPLEFT" else -box.t
            lines.append((top,box.l,box.r,abs(box.t-box.b),cell.text.strip()))
    if not lines:
        return ""
    lines.sort()
    left = min(r[1] for r in lines)
    right = max(r[2] for r in lines)
    width = max(1,right-left)
    height = median(r[3] for r in lines)
    def read_band(band):
        if not band:
            return []
        middle = left + width/2
        west = [r for r in band if r[2] <= middle]
        east = [r for r in band if r[1] >= middle]
        if (len(west)+len(east)==len(band) and min(len(west),len(east)) >= 3 and
                median(len(r[4]) for r in band)>33):
            return [r[4] for r in west+east]
        rows = []
        for line in band:
            if not rows or abs(line[0]-rows[-1][0][0]) > max(1,height*.35):
                rows.append([])
            rows[-1].append(line)
        return [" | ".join(r[4] for r in sorted(row,key=lambda r:r[1])) for row in rows]
    output, band = [], []
    for line in lines:
        if line[2]-line[1] > .65*width:
            output.extend(read_band(band))
            band = []
            output.append(line[4])
        else:
            band.append(line)
    return "\n".join(output+read_band(band))
