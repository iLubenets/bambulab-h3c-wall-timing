"""Count actual tool changes between passes at a fixed point on each example box."""
import csv
import hashlib
import math
import re
import sys
import zipfile
from pathlib import Path
from wall_order import choose, propose

ROOT = Path(__file__).parent / 'example'


def read(stem):
    with zipfile.ZipFile(ROOT / (stem + '.gcode.3mf')) as z:
        member = 'Metadata/plate_1.gcode'
        g = z.read(member)
        assert hashlib.md5(g).hexdigest().upper() == z.read(member+'.md5').decode().strip().upper()
    layer = swaps = 0
    x = y = xy_time = 0.0
    tool = None
    wall = False
    speed = 0
    hits, order, counts = {}, {}, {}
    for line in g.decode().splitlines():
        if line.startswith('; MACHINE_END_GCODE_START'):
            break
        if line.startswith('; Z_HEIGHT:'):
            layer += 1
            order[layer] = []
            counts[layer] = 0
        if line.startswith('; FEATURE:'):
            wall = line.strip() == '; FEATURE: Outer wall'
        cmd = line.partition(';')[0].strip()
        if re.fullmatch('T[012]', cmd):
            new = int(cmd[1:]) + 1
            if layer and tool != new:
                swaps += 1
                counts[layer] += 1
            tool = new
        if not layer or not cmd.startswith(('G0 ', 'G1 ', 'G2 ', 'G3 ')):
            continue
        v = {k:float(w) for k,w in re.findall(r'([XYEFIJ])([-0-9.]+)',cmd)}
        u, w = v.get('X', x), v.get('Y', y)
        speed = v.get('F', speed)
        dist = math.hypot(u-x,w-y)
        if 'I' in v and 'J' in v:
            i,j = v['I'],v['J']
            angle = math.atan2(w-y-j,u-x-i) - math.atan2(-j,-i)
            dist = math.hypot(i,j) * ((angle if cmd.startswith('G3 ') else -angle) % (2*math.pi))
        elapsed = dist * 60 / speed if dist else 0
        if v.get('E',0)>0 and wall and dist:
            if not order[layer] or order[layer][-1] != tool:
                order[layer].append(tool)
            mid = 105 + 30*tool
            ymin = 155 if tool == 2 else 150
            if min(x,u) <= mid < max(x,u) and abs(y-w)<.001 and ymin < y < ymin+.45:
                assert (layer,tool) not in hits
                hits[layer,tool] = (swaps,xy_time+elapsed*(mid-x)/(u-x))
        x,y,xy_time = u,w,xy_time+elapsed
    assert layer == 50 and len(hits) == 150 and swaps == 100
    rows = []
    for i in range(1,layer+1):
        times = [round(hits[i,t][1]-hits[i-1,t][1],5) if i>1 else '' for t in (1,2,3)]
        ds = [hits[i,t][0]-hits[i-1,t][0] if i>1 else '' for t in (1,2,3)]
        rows.append([stem,i,'-'.join(map(str,order[i])),counts[i],*ds,*times])
    return rows, list(map(tuple,order.values()))


def main():
    a, auto = read('auto')
    b, alt = read('priority-1')
    assert [r[3] for r in a] == [r[3] for r in b]
    assert set(r[4] for r in a[7:42]) == {0,4}
    assert set(r[4] for r in b[7:42]) == {2}
    assert propose(auto,1) == alt
    for records in (a,b):
        for t in range(1,4):
            rows = records[7:42]
            times = [r[6+t] for r in rows]
            print(rows[0][0], 'box',t,'changes per revisit', sorted(set(r[3+t] for r in rows)),
                  'XY time %.2f to %.2f s' % (min(times),max(times)))
    # Full precision Studio total_predication from the original CLI result.json files.
    seconds = (1765.5811767578125, 1763.8533935546875)
    for extra in (0,4,9):
        scores = {t: [[r[6+t] + extra*r[3+t] for r in records[7:42]] for records in (a,b)] for t in (1,2,3)}
        assert choose(auto,alt,1,[],seconds,scores)==alt
        assert choose(auto,alt,1,[3],seconds,scores)==auto
    if '--csv' in sys.argv:
        with open('swaps.csv','w',newline='')as f:
            out=csv.writer(f)
            out.writerow(['project','layer','order','changes_in_layer','between_A','between_B','between_C','xy_A_s','xy_B_s','xy_C_s'])
            out.writerows(a+b)


if __name__ == '__main__':
    main()
