"""THE WORLD NEWS, 3 December 2026. Original stdlib newspaper renderer."""
import json
import math
import os
from pathlib import Path
import struct
import zlib

ROOT = Path(__file__).resolve().parent
W = H = 1024
PAPER = (250, 242, 222)
INK = (30, 37, 42)
CRIMSON = (159, 35, 48)
TEAL = (0, 105, 115)
OCHRE = (170, 98, 14)
GREEN = (36, 107, 65)
NAVY = (36, 65, 115)
PLUM = (114, 47, 107)
WHITE = (255, 250, 237)
COLORS = [CRIMSON, TEAL, OCHRE, GREEN, NAVY, PLUM]
PIX = bytearray(PAPER * (W * H))
AUDIT = []
CARDS = []
VISUALS = []


def rect(x, y, w, h, color):
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(W, int(x+w)), min(H, int(y+h))
    row = bytes(color) * max(0, x1-x0)
    for yy in range(y0, y1):
        p = (yy*W+x0)*3
        PIX[p:p+len(row)] = row


def polygon(points, color):
    for yy in range(max(0, math.floor(min(p[1] for p in points))),
                    min(H, math.ceil(max(p[1] for p in points)))):
        scan = yy + .5
        cuts = []
        for a, b in zip(points, points[1:]+points[:1]):
            if (a[1] <= scan < b[1]) or (b[1] <= scan < a[1]):
                cuts.append(a[0]+(scan-a[1])*(b[0]-a[0])/(b[1]-a[1]))
        cuts.sort()
        for l, r in zip(cuts[::2], cuts[1::2]):
            rect(math.ceil(l-.5), yy, math.ceil(r-.5)-math.ceil(l-.5), 1, color)


def line(x0, y0, x1, y1, color, thick=1):
    length = math.hypot(x1-x0, y1-y0)
    n = max(1, math.ceil(length*1.5))
    for i in range(n+1):
        t = i/n
        rect(round(x0+(x1-x0)*t), round(y0+(y1-y0)*t), thick, thick, color)


def circle(x, y, r, color):
    polygon([(x+math.cos(i*math.pi/24)*r, y+math.sin(i*math.pi/24)*r)
             for i in range(48)], color)


class Font:
    """Read native TrueType metrics, cmap format 4 and quadratic contours."""
    def __init__(self, path):
        self.data = path.read_bytes()
        d = self.data
        u16 = lambda p: struct.unpack_from('>H', d, p)[0]
        u32 = lambda p: struct.unpack_from('>I', d, p)[0]
        tables = {}
        for i in range(u16(4)):
            p = 12 + 16*i
            tables[d[p:p+4].decode('ascii')] = u32(p+8)
        self.t = tables
        self.em = u16(tables['head']+18)
        self.longloc = struct.unpack_from('>h', d, tables['head']+50)[0]
        self.nmetrics = u16(tables['hhea']+34)
        self.nglyph = u16(tables['maxp']+4)
        self.locs = [u32(tables['loca']+4*i) if self.longloc else
                     u16(tables['loca']+2*i)*2 for i in range(self.nglyph+1)]
        cmap = tables['cmap']
        candidates = []
        for i in range(u16(cmap+2)):
            p = cmap+4+8*i
            sub = cmap+u32(p+4)
            if u16(sub) == 4:
                candidates.append(sub)
        self.cmap = candidates[-1]
        self.cache = {}
        self.outlines = {}

    def gid(self, ch):
        d, p = self.data, self.cmap
        u = lambda q: struct.unpack_from('>H', d, q)[0]
        n = u(p+6)//2
        code = ord(ch)
        ends, starts = p+14, p+16+2*n
        deltas, ranges = starts+2*n, starts+4*n
        for i in range(n):
            if u(starts+2*i) <= code <= u(ends+2*i):
                delta, offset = u(deltas+2*i), u(ranges+2*i)
                if not offset:
                    return (code+delta)&65535
                g = u(ranges+2*i+offset+2*(code-u(starts+2*i)))
                return (g+delta)&65535 if g else 0
        raise ValueError('Unmapped character: '+repr(ch))

    def advance(self, ch, size):
        g = self.gid(ch)
        p = self.t['hmtx']+4*min(g, self.nmetrics-1)
        return struct.unpack_from('>H', self.data, p)[0]*size/self.em

    def contours(self, g):
        if g in self.outlines:
            return self.outlines[g]
        if self.locs[g] == self.locs[g+1]:
            return []
        d = self.data
        p = self.t['glyf']+self.locs[g]
        n = struct.unpack_from('>h', d, p)[0]
        if n < 0:
            raise ValueError('Composite glyph not required by ASCII copy')
        ends = list(struct.unpack_from('>'+str(n)+'H', d, p+10))
        p += 10+2*n
        instr = struct.unpack_from('>H', d, p)[0]
        p += 2+instr
        flags = []
        while len(flags) < ends[-1]+1:
            f = d[p]
            p += 1
            flags.append(f)
            if f & 8:
                count = d[p]
                p += 1
                flags.extend([f]*count)
        coordinates = []
        for shortbit, samebit in [(2, 16), (4, 32)]:
            value, values = 0, []
            for f in flags:
                if f & shortbit:
                    delta = d[p] * (1 if f & samebit else -1)
                    p += 1
                elif f & samebit:
                    delta = 0
                else:
                    delta = struct.unpack_from('>h', d, p)[0]
                    p += 2
                value += delta
                values.append(value)
            coordinates.append(values)
        result, start = [], 0
        for end in ends:
            pts = [(coordinates[0][i], coordinates[1][i], bool(flags[i]&1))
                   for i in range(start, end+1)]
            expanded = []
            for i, a in enumerate(pts):
                b = pts[(i+1)%len(pts)]
                expanded.append(a)
                if not a[2] and not b[2]:
                    expanded.append(((a[0]+b[0])/2, (a[1]+b[1])/2, True))
            first = next(i for i, a in enumerate(expanded) if a[2])
            expanded = expanded[first:]+expanded[:first]
            expanded.append(expanded[0])
            flat, i = [expanded[0][:2]], 1
            while i < len(expanded):
                b = expanded[i]
                if b[2]:
                    flat.append(b[:2])
                    i += 1
                else:
                    a, c = flat[-1], expanded[i+1]
                    for j in range(1, 9):
                        t = j/8
                        flat.append(((1-t)**2*a[0]+2*t*(1-t)*b[0]+t*t*c[0],
                                     (1-t)**2*a[1]+2*t*(1-t)*b[1]+t*t*c[1]))
                    i += 2
            result.append(flat)
            start = end+1
        self.outlines[g] = result
        return result

    def mask(self, ch, size):
        key = (ch, size)
        if key in self.cache:
            return self.cache[key]
        contours = self.contours(self.gid(ch))
        if not contours:
            return (0, 0, 0, 0, b'')
        scale = size/self.em
        paths = [[(x*scale, -y*scale) for x, y in path] for path in contours]
        x0 = math.floor(min(x for path in paths for x, y in path))
        y0 = math.floor(min(y for path in paths for x, y in path))
        x1 = math.ceil(max(x for path in paths for x, y in path))
        y1 = math.ceil(max(y for path in paths for x, y in path))
        w, h, aa = x1-x0, y1-y0, 3
        accum = bytearray(w*h)
        # Nonzero winding preserves counters and overlapping contour direction.
        for sy in range(h*aa):
            y = y0+(sy+.5)/aa
            cuts = []
            for path in paths:
                for a, b in zip(path, path[1:]+path[:1]):
                    if (a[1] <= y < b[1]) or (b[1] <= y < a[1]):
                        x = a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1])
                        cuts.append((x, 1 if b[1] > a[1] else -1))
            cuts.sort()
            winding, previous = 0, 0
            for x, sign in cuts:
                if winding:
                    left = max(0, math.ceil((previous-x0)*aa-.5))
                    right = min(w*aa, math.ceil((x-x0)*aa-.5))
                    for sx in range(left, right):
                        accum[(sy//aa)*w+sx//aa] += 1
                winding += sign
                previous = x
        result = (x0, y0, w, h, bytes(round(v*255/(aa*aa)) for v in accum))
        self.cache[key] = result
        return result


REGULAR = Font(ROOT/'fonts'/'LiberationSerif-Regular.ttf')
BOLD = Font(ROOT/'fonts'/'LiberationSerif-Bold.ttf')


def width(s, size, bold=False):
    font = BOLD if bold else REGULAR
    return sum(font.advance(ch, size) for ch in s)


def text(s, x, baseline, size, color=INK, bold=False, group='page'):
    font = BOLD if bold else REGULAR
    cursor = x
    bounds = []
    for ch in s:
        dx, dy, w, h, mask = font.mask(ch, size)
        xx, yy = round(cursor)+dx, round(baseline)+dy
        if w and h:
            bounds.append((xx, yy, xx+w, yy+h))
        for row in range(h):
            for col in range(w):
                a = mask[row*w+col]
                px, py = xx+col, yy+row
                if a and 0 <= px < W and 0 <= py < H:
                    p = (py*W+px)*3
                    for k in range(3):
                        PIX[p+k] = (color[k]*a+PIX[p+k]*(255-a)+127)//255
        cursor += font.advance(ch, size)
    if bounds:
        box = [min(b[0] for b in bounds), min(b[1] for b in bounds),
               max(b[2] for b in bounds), max(b[3] for b in bounds)]
        assert box[0] >= 0 and box[1] >= 0 and box[2] <= W and box[3] <= H, (s, box)
        AUDIT.append({'text': s, 'box': box, 'group': group, 'size': size})
    return cursor


def centered(s, x, baseline, w, size, color=INK, bold=False, group='page'):
    text(s, x+(w-width(s, size, bold))/2, baseline, size, color, bold, group)


def wrap(s, w, size, bold=False):
    result, current = [], ''
    for word in s.split():
        test = (current+' '+word).strip()
        if width(test, size, bold) > w:
            if not current:
                raise ValueError('Word wider than column: '+word)
            result.append(current)
            current = word
        else:
            current = test
    if current:
        result.append(current)
    return result


def paragraph(s, x, y, w, size, leading, max_lines, color=INK, bold=False, group='page'):
    lines = wrap(s, w, size, bold)
    assert len(lines) <= max_lines, (s, lines, max_lines)
    for i, value in enumerate(lines):
        text(value, x, y+i*leading, size, color, bold, group)
    return y+len(lines)*leading


# Original hand-simplified country silhouettes: locator symbols, not border claims.
MAPS = {
 'UKRAINE': [(0,25),(17,18),(20,5),(38,7),(45,0),(55,12),(75,10),(80,20),(98,27),(89,40),(70,39),(64,49),(48,45),(38,57),(31,42),(14,39)],
 'INDIA': [(29,0),(48,7),(51,18),(63,24),(77,24),(88,15),(100,20),(84,36),(68,34),(62,55),(51,73),(43,100),(35,86),(24,64),(22,48),(7,39),(0,25),(20,24)],
 'U.S.A.': [(0,7),(27,12),(44,10),(58,17),(79,10),(85,0),(99,8),(90,26),(75,31),(70,47),(61,48),(58,34),(35,35),(24,27),(16,31),(7,24)],
 'ETHIOPIA': [(13,1),(44,0),(58,16),(84,22),(99,39),(80,59),(51,71),(27,67),(16,49),(0,39),(7,19)],
 'CHINA': [(12,24),(23,17),(32,24),(44,17),(55,14),(65,0),(77,8),(77,18),(94,26),(100,35),(84,44),(89,54),(77,61),(75,75),(58,79),(51,67),(35,73),(26,59),(11,55),(0,39)],
 'FRANCE': [(36,0),(59,10),(74,10),(91,33),(80,48),(88,65),(63,79),(42,74),(24,80),(15,55),(18,39),(0,21),(22,24)],
 'BELGIUM': [(0,27),(25,10),(44,0),(65,18),(80,18),(99,39),(83,56),(80,79),(55,68),(42,45),(18,41)],
 'SWITZERLAND': [(0,30),(22,13),(39,19),(55,0),(66,14),(88,8),(100,32),(77,40),(69,58),(50,47),(31,61),(19,47)],
}


def locator(name, x, y, w, h, color, group):
    rect(x, y, w, h, (239, 228, 205))
    VISUALS.append({'type': 'country_locator', 'country': name, 'group': group,
                    'box': [x, y, x+w, y+h-15]})
    shape = MAPS[name]
    maxx, maxy = max(p[0] for p in shape), max(p[1] for p in shape)
    scale = min((w-14)/maxx, (h-23)/maxy)
    ox, oy = x+(w-maxx*scale)/2, y+5
    pts = [(ox+a*scale, oy+b*scale) for a, b in shape]
    polygon(pts, color)
    # Fine engraved hatch strokes stay inside the silhouette by scan intersection.
    for yy in range(int(oy)+5, int(oy+maxy*scale), 5):
        cuts = []
        for a, b in zip(pts, pts[1:]+pts[:1]):
            if (a[1] <= yy < b[1]) or (b[1] <= yy < a[1]):
                cuts.append(a[0]+(yy-a[1])*(b[0]-a[0])/(b[1]-a[1]))
        cuts.sort()
        for a, b in zip(cuts[::2], cuts[1::2]):
            line(a+2, yy, b-2, yy, WHITE)
    centered(name, x, y+h-4, w, 9, color, True, group)
    return [x, y, x+w, y+h]


# Numbering is stable against the verification ledger; gaps are rejected candidates.
STORIES = [
 (1,'lead','UKRAINE','Russian strike hits Kyiv mall','Four killed at a shopping centre, city officials say, as new daytime attacks hit the capital.'),
 (3,'major','WMO / GENEVA','El Nino into 2027','WMO outlook: conditions almost certain through March; heat and rainfall risks persist.'),
 (2,'major','INDIA','Women\'s quota bills pass','Parliament clears 33% reservation linked to redrawn seats; rollout aimed at 2029.'),
 (4,'major','U.S. / TECHNOLOGY','Huang faces Senate','Nvidia chief questioned over restricted AI chips reaching China.'),
 (5,'major','ETHIOPIA','Presidential shift approved','Lawmakers back replacing the parliamentary system; Abiy transition still ahead.'),
 (6,'major','CHINA / N. KOREA','Kim ends China state visit','Visit concludes after Xi talks and a tour of Tianjin.'),
 (8,'major','FRANCE / DENMARK','Nuclear deterrence pact','Leaders agree a cooperation framework, within existing Danish nuclear policy.'),
 (31,'major','EU / BRUSSELS','EU warns Meta on scams','Preliminary findings fault scam-ad controls. Meta rejects them; no fine yet.'),
 (7,'secondary','GAZA','Floods swamp tent camps','Thursday: authorities report a child drowned; displaced families seek dry shelter.'),
 (9,'secondary','NEPAL','Missing declared dead','New legal declaration concerns victims of August floods, not a new disaster.'),
 (10,'secondary','SOUTH KOREA','Kim Keon Hee: 5 years','Supreme Court upholds ex-first lady\'s prison term in luxury-gifts case.'),
 (11,'secondary','MALAYSIA','Muhyiddin acquitted','Sedition case ends after royal pardon, lawyer says. Other cases unaffected.'),
 (12,'secondary','INDONESIA','Rare-earth find announced','Prabowo claims deposits worth over $200bn; valuation not independently verified.'),
 (13,'secondary','CANADA','Carney resets climate plan','Says earlier emissions targets will be missed; favors investment-led approach.'),
 (14,'secondary','BRAZIL','Factory output falls 0.2%','October monthly figures released today extend the industrial downturn.'),
 (15,'secondary','ARGENTINA','Copper project gets go-ahead','BHP and Lundin approve $8.7bn first-stage investment; not production yet.'),
 (16,'secondary','VENEZUELA','UN: $21.95bn to rebuild','New recovery estimate after June earthquakes; not funding secured.'),
 (17,'secondary','SOUTH AFRICA','Coalition choice falls to DA','Ramaphosa awaits partner\'s decision on staying; no collapse announced.'),
 (18,'secondary','EGYPT','Non-oil downturn deepens','November PMI falls to 46.4 in survey released today; below 50 is contraction.'),
 (22,'secondary','U.S. / HEALTH','One in three skipped care','New Gallup poll: cost kept adults or household members from needed treatment.'),
 (39,'secondary','SCIENCE / INDONESIA','Ancient wallaby voyages','New study: humans carried live wallabies over 100km of sea some 42,000 years ago.'),
 (42,'secondary','CULTURE / ALGERIA','Zellige joins UNESCO heritage','Mosaic-art inscription revives Morocco dispute; not a ruling on exclusive ownership.'),
 (19,'brief','CHINA','Services grow; jobs shrink','November private PMI: 51.4.'),
 (20,'brief','EUROZONE','Services growth subdued','November PMI holds at 51.4.'),
 (21,'brief','AUSTRALIA','Shares rise a sixth day','ASX 200 closes 0.6% higher.'),
 (23,'brief','GAZA FORCE','500 troops possible','US general: within 60 days.'),
 (24,'brief','SAUDI ARABIA','Riyadh: four reported hurt','Officials cite missile debris.'),
 (25,'brief','SYRIA','Navy commander dies','During exercise in Saudi Arabia.'),
 (26,'brief','ISRAEL','Eisenkot wins fresh backing','Bennett allies revive coalition bid.'),
 (27,'brief','CURRENCIES','Dollar at 21-month high','Traders bet on US rate increases.'),
 (28,'brief','UNITED NATIONS','Disability rights in focus','Today\'s observance: CRPD at 20.'),
 (29,'brief','SPACE / PLANNED','Europa Clipper Earth flyby','PLANNED today, 20:14 UTC.'),
 (30,'brief','SPAIN','Bird-flu restrictions start','Poultry curbs in high-risk areas.'),
 (32,'brief','VATICAN','Panel faults abuse response','New report cites gaslighting.'),
 (33,'brief','EU / RUSSIA','Visa restrictions tightened','Ministers agree tourist curbs.'),
 (34,'brief','RUSSIA / SPACE','Rassvet satellites launched','Company reports new orbital batch.'),
 (36,'brief','GERMANY','Russian envoy summoned','Protest over Kyiv embassy damage.'),
 (40,'brief','CRICKET / WBBL','Perth reaches the final','Super Over win; Mooney 100 not out.'),
 (41,'brief','GOLF / AUSTRALIA','McIlroy opens with 71','Even-par first round at Kingston Heath.'),
 (43,'brief','N. KOREA / CULTURE','Taekwondo on UNESCO list','North Korean nomination inscribed.'),
 (45,'brief','SOUTH AFRICA','Private-sector PMI: 48.8','November survey: downturn deepens.'),
 (46,'brief','WHO / GHANA','Health sovereignty urged','Accra speech backs local production.'),
]


def panel(x, y, w, h, color, group):
    rect(x, y, w, h, WHITE)
    rect(x, y, w, 4, color)
    CARDS.append({'group': group, 'box': [x, y, x+w, y+h]})


def major(story, x, y, w, h, color, country):
    sid, level, tag, title, body = story
    group = 'story-'+str(sid)
    panel(x, y, w, h, color, group)
    rect(x, y, w, 23, color)
    text(f'{sid:02d}  {tag}', x+9, y+18, 11, WHITE, True, group)
    visual = locator(country, x+w-82, y+28, 73, h-37, color, group)
    headline_width = w-101
    headline_size = 23 if sid == 3 else 21
    title_lines = wrap(title, headline_width, headline_size, True)
    assert len(title_lines) <= 3
    for i, s in enumerate(title_lines):
        text(s, x+9, y+42+i*23, headline_size, color, True, group)
    body_y = y+42+len(title_lines)*23
    paragraph(body, x+9, body_y, headline_width, 12, 13, 5, group=group)
    return visual


def main():
    # Compact masthead and rich spot inks retain the mid-century press identity.
    rect(12, 12, 1000, 3, INK)
    centered('INDEPENDENT INTERNATIONAL DAILY  /  LATE EDITION', 16, 27, 992, 10, NAVY, True)
    centered('THE WORLD NEWS', 12, 77, 1000, 62, INK, True)
    rect(12, 87, 1000, 3, INK)
    centered('THURSDAY, DECEMBER 3, 2026', 12, 105, 1000, 19, CRIMSON, True)
    text('VOL. III', 17, 104, 10, INK)
    text('REPORTING CUTOFF 20:00 UTC', 848, 104, 10, INK)

    lead = STORIES[0]
    group = 'story-1'
    panel(12, 115, 650, 166, CRIMSON, group)
    rect(12, 115, 650, 26, CRIMSON)
    text('01  UKRAINE  /  THE DAY\'S LEAD', 22, 135, 12, WHITE, True, group)
    text('RUSSIAN STRIKE', 22, 173, 39, CRIMSON, True, group)
    text('HITS KYIV MALL', 22, 213, 39, INK, True, group)
    paragraph(lead[4], 22, 236, 395, 14, 16, 3, group=group)
    locator('UKRAINE', 443, 145, 97, 72, CRIMSON, group)
    # Symbolic damaged storefront, not a documentary reconstruction.
    VISUALS.append({'type': 'symbolic_storefront', 'group': group,
                    'box': [548, 145, 652, 256]})
    rect(553, 164, 94, 64, (218, 202, 172))
    polygon([(548,164),(582,146),(611,154),(624,145),(651,166)], CRIMSON)
    for xx in [560, 588, 616]:
        rect(xx, 177, 22, 45, INK)
        line(xx+2, 179, xx+19, 218, OCHRE, 2)
    line(552, 228, 648, 228, INK, 2)
    for k in range(6):
        line(552, 235+k*4, 645-k*4, 232+k*4, OCHRE)
    text('KYIV', 443, 234, 12, CRIMSON, True, group)
    text('Four killed, officials say', 443, 271, 13, INK, True, group)

    visuals = []
    visuals.append(major(STORIES[1], 670, 115, 342, 166, TEAL, 'SWITZERLAND'))
    countries = ['INDIA','U.S.A.','ETHIOPIA','CHINA','FRANCE','BELGIUM']
    for i, story in enumerate(STORIES[2:8]):
        row, col = divmod(i, 3)
        x, y = 12+col*336, 289+row*127
        visuals.append(major(story, x, y, 328, 119, COLORS[(i+2)%6], countries[i]))

    rect(12, 540, 1000, 18, NAVY)
    text('WORLD DISPATCHES', 20, 553, 12, WHITE, True)
    text('POLITICS  /  CLIMATE  /  ECONOMY  /  HEALTH  /  CULTURE', 531, 553, 10, WHITE, True)
    secondary = [s for s in STORIES if s[1] == 'secondary']
    for i, story in enumerate(secondary):
        sid, _, tag, title, body = story
        if i < 12:
            row, col = divmod(i, 4)
            x, y, w, h = 12+col*252, 564+row*61, 244, 57
        else:
            x, y, w, h = 12+(i-12)*504, 747, 496, 59
        color = COLORS[i%6]
        group = 'story-'+str(sid)
        panel(x, y, w, h, color, group)
        text(f'{sid:02d}  {tag}', x+6, y+14, 9, color, True, group)
        size = 15 if i < 12 else 18
        text(title, x+6, y+31, size, INK, True, group)
        paragraph(body, x+6, y+43, w-12, 11, 11, 2, group=group)

    rect(12, 812, 1000, 18, PLUM)
    text('THE WIRE  /  TWENTY MORE REPORTS', 20, 825, 12, WHITE, True)
    briefs = [s for s in STORIES if s[1] == 'brief']
    for i, story in enumerate(briefs):
        sid, _, tag, title, body = story
        row, col = divmod(i, 5)
        x, y, w, h = 12+col*201, 836+row*37, 196, 35
        color = COLORS[(col+row)%6]
        group = 'story-'+str(sid)
        rect(x, y, 2, h, color)
        CARDS.append({'group': group, 'box': [x, y, x+w, y+h]})
        text(f'{sid:02d}  {tag}', x+6, y+9, 8, color, True, group)
        text(title, x+6, y+20, 11.5, INK, True, group)
        text(body, x+6, y+32, 10, INK, False, group)
    rect(12, 988, 1000, 3, INK)
    centered('THE WORLD IN ONE DAY — DECEMBER 3, 2026', 12, 1006, 1000, 18, INK, True)
    centered('42 REPORTS  |  ORIGINAL EDITORIAL DRAWINGS  |  SCHEMATIC LOCATORS, NOT BORDER CLAIMS', 12, 1019, 1000, 9, NAVY)

    ids = [s[0] for s in STORIES]
    assert len(ids) == len(set(ids)) == 42
    violations = []
    for item in AUDIT:
        card = next((c for c in CARDS if c['group'] == item['group']), None)
        if card:
            a, b = item['box'], card['box']
            if not (b[0] <= a[0] and b[1] <= a[1] and a[2] <= b[2] and a[3] <= b[3]):
                violations.append({'kind':'card_overflow','item':item,'card':card})
    for i, a in enumerate(AUDIT):
        for b in AUDIT[i+1:]:
            aa, bb = a['box'], b['box']
            if min(aa[2],bb[2]) > max(aa[0],bb[0]) and min(aa[3],bb[3]) > max(aa[1],bb[1]):
                violations.append({'kind':'text_collision','a':a,'b':b})
    for item in AUDIT:
        for visual in VISUALS:
            a, b = item['box'], visual['box']
            if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]):
                violations.append({'kind': 'text_visual_collision', 'item': item, 'visual': visual})
    output = Path(os.environ.get('MAKEFUN_OUTPUT_DIR','/output'))
    output.mkdir(parents=True, exist_ok=True)
    if os.environ.get('MAKEFUN_LAYOUT_AUDIT'):
        (output/'layout-audit.json').write_text(json.dumps({'stories':ids,'text':AUDIT,'cards':CARDS,'visuals':VISUALS,'violations':violations},indent=2))
    assert not violations, json.dumps(violations[:8])
    raw = b''.join(b'\x00'+PIX[y*W*3:(y+1)*W*3] for y in range(H))
    def chunk(name, payload):
        return struct.pack('>I',len(payload))+name+payload+struct.pack('>I',zlib.crc32(name+payload)&0xffffffff)
    png = (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',W,H,8,2,0,0,0))+
           chunk(b'IDAT',zlib.compress(raw,9))+chunk(b'IEND',b''))
    assert len(png) <= 1048576
    (output/'entry.png').write_bytes(png)
    print(json.dumps({'output':str(output/'entry.png'),'stories':len(ids),'bytes':len(png),'text_lines':len(AUDIT),'layout_violations':len(violations)}))


if __name__ == '__main__':
    main()
