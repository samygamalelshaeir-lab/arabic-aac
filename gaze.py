"""Experimental gaze from standard face mesh iris landmarks (not eye-tracker hardware)."""
from math import hypot
from statistics import median

TARGETS = ((.13, .09), (.87, .09), (.87, .89), (.13, .89))


def estimate(face, width, height):
    pts = face.landmark
    if len(pts) < 478:
        return None
    estimates = []
    for ia, ib, iu, il, ic in [(33, 133, 159, 145, 468), (362, 263, 386, 374, 473)]:
        a,b,u,l,c = (pts[i] for i in (ia,ib,iu,il,ic))
        if b.x < a.x:
            a,b=b,a
        dx,dy=(b.x-a.x)*width,(b.y-a.y)*height
        scale=hypot(dx,dy)
        if scale < width * .018:
            return None
        ux,uy=dx/scale,dy/scale
        def uv(x,y):
            x,y=x*width,y*height
            return (x*ux+y*uy)/scale,(-x*uy+y*ux)/scale
        _, gap = uv(l.x-u.x, l.y-u.y)
        if abs(gap) < .12:  # blink/closed eye, do not count toward dwell
            return None
        x,y=uv(c.x-a.x,c.y-a.y)
        if not -.08 < x < 1.08 or not -.4 < y < .4:
            return None
        estimates.append((x,y,c.x,c.y))
    return tuple(sum(v[i] for v in estimates) / 2 for i in range(4))


class GazeCalibration:
    def __init__(self):
        self.reset()

    def reset(self):
        self.points = []
        self.samples = []
        self.baseline = None
        self.min = self.axes = None
        self.last_frame = None
        self.error = False

    @property
    def ready(self):
        return self.axes is not None

    def feed(self, raw, stamp, now):
        if self.ready or stamp == self.last_frame:
            return
        self.last_frame = stamp
        if raw is None:
            self.samples.clear()
            self.baseline = now
            return
        if self.baseline is None:
            self.baseline = now
        if now - self.baseline < .9:
            return
        self.samples.append(raw[:2])
        if len(self.samples) < 12 or now - self.baseline < 1.5:
            return
        self.points.append(tuple(median(p[i] for p in self.samples) for i in (0,1)))
        # Wait for eyes to travel to the next corner; do not reuse old frames.
        self.samples.clear()
        self.baseline = now
        if len(self.points) != 4:
            return
        a,b,c,d=self.points
        x=((b[0]+c[0]-a[0]-d[0])/2,(b[1]+c[1]-a[1]-d[1])/2)
        y=((d[0]+c[0]-a[0]-b[0])/2,(d[1]+c[1]-a[1]-b[1])/2)
        det=x[0]*y[1]-x[1]*y[0]
        if hypot(*x)<.018 or hypot(*y)<.012 or abs(det)<.00025:
            self.reset()
            self.error = True
            self.baseline = now + .7
            return
        self.min=tuple(sum(p[i] for p in self.points)/4 for i in (0,1))
        self.axes=x,y,det
        self.error=False

    def map(self, raw):
        if not self.ready or raw is None:
            return None
        x,y,det=self.axes
        dx,dy=raw[0]-self.min[0],raw[1]-self.min[1]
        a=(dx*y[1]-dy*y[0])/det
        b=(x[0]*dy-x[1]*dx)/det
        return max(0.,min(1.,.5+a*.74)),max(0.,min(1.,.49+b*.8))
