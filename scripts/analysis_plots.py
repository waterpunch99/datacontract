"""Standalone data figures using the installed Cairo SVG/PNG backend.

No network/pip dependency. Plot coordinates use doubles; money labels and source
CSV values remain exact integer cents. This module does not edit existing images.
"""
import ctypes as c
import ctypes.util
import math
from decimal import Decimal
from pathlib import Path


class Extents(c.Structure):
    _fields_ = [(name,c.c_double) for name in ['x_bearing','y_bearing','width','height','x_advance','y_advance']]


def backend():
    path = ctypes.util.find_library('cairo')
    if not path:
        raise RuntimeError('Figures require system libcairo2 (tested Cairo 1.18.4); no Python plotting package needed')
    lib = c.CDLL(path)
    signatures = {
      'cairo_version_string':(c.c_char_p,[]),
      'cairo_svg_surface_create':(c.c_void_p,[c.c_char_p,c.c_double,c.c_double]),
      'cairo_image_surface_create':(c.c_void_p,[c.c_int,c.c_int,c.c_int]),
      'cairo_create':(c.c_void_p,[c.c_void_p]),
      'cairo_destroy':(None,[c.c_void_p]),'cairo_surface_destroy':(None,[c.c_void_p]),
      'cairo_surface_finish':(None,[c.c_void_p]),
      'cairo_surface_status':(c.c_int,[c.c_void_p]),
      'cairo_status':(c.c_int,[c.c_void_p]),
      'cairo_surface_write_to_png':(c.c_int,[c.c_void_p,c.c_char_p]),
      'cairo_set_source_rgb':(None,[c.c_void_p,c.c_double,c.c_double,c.c_double]),
      'cairo_paint':(None,[c.c_void_p]),
      'cairo_set_line_width':(None,[c.c_void_p,c.c_double]),
      'cairo_rectangle':(None,[c.c_void_p,c.c_double,c.c_double,c.c_double,c.c_double]),
      'cairo_fill':(None,[c.c_void_p]),'cairo_stroke':(None,[c.c_void_p]),
      'cairo_move_to':(None,[c.c_void_p,c.c_double,c.c_double]),
      'cairo_line_to':(None,[c.c_void_p,c.c_double,c.c_double]),
      'cairo_arc':(None,[c.c_void_p,c.c_double,c.c_double,c.c_double,c.c_double,c.c_double]),
      'cairo_select_font_face':(None,[c.c_void_p,c.c_char_p,c.c_int,c.c_int]),
      'cairo_set_font_size':(None,[c.c_void_p,c.c_double]),
      'cairo_show_text':(None,[c.c_void_p,c.c_char_p]),
      'cairo_text_extents':(None,[c.c_void_p,c.c_char_p,c.POINTER(Extents)]),
      'cairo_save':(None,[c.c_void_p]),'cairo_restore':(None,[c.c_void_p]),
      'cairo_translate':(None,[c.c_void_p,c.c_double,c.c_double]),
      'cairo_rotate':(None,[c.c_void_p,c.c_double])}
    for name,(restype,argtypes) in signatures.items():
        fn = getattr(lib,name); fn.restype=restype; fn.argtypes=argtypes
    return lib,path


class Canvas:
    def __init__(self,lib,ctx):
        self.lib,self.ctx = lib,ctx

    def color(self,rgb):
        self.lib.cairo_set_source_rgb(self.ctx,*rgb)

    def rect(self,x,y,w,h,color):
        self.color(color); self.lib.cairo_rectangle(self.ctx,x,y,w,h); self.lib.cairo_fill(self.ctx)

    def line(self,points,color=(.2,.25,.3),width=1.5):
        self.color(color); self.lib.cairo_set_line_width(self.ctx,width)
        self.lib.cairo_move_to(self.ctx,*points[0])
        for point in points[1:]:
            self.lib.cairo_line_to(self.ctx,*point)
        self.lib.cairo_stroke(self.ctx)

    def circle(self,x,y,r,color):
        self.color(color); self.lib.cairo_arc(self.ctx,x,y,r,0,2*math.pi); self.lib.cairo_fill(self.ctx)

    def text(self,x,y,value,size=15,color=(.12,.17,.22),align='left',bold=False):
        raw = str(value).encode('utf-8')
        self.lib.cairo_select_font_face(self.ctx,b'DejaVu Sans',0,1 if bold else 0)
        self.lib.cairo_set_font_size(self.ctx,size); self.color(color)
        ex = Extents(); self.lib.cairo_text_extents(self.ctx,raw,c.byref(ex))
        if align=='center': x -= ex.width/2+ex.x_bearing
        if align=='right': x -= ex.width+ex.x_bearing
        self.lib.cairo_move_to(self.ctx,x,y); self.lib.cairo_show_text(self.ctx,raw)

    def vertical(self,x,y,text,size=14):
        self.lib.cairo_save(self.ctx); self.lib.cairo_translate(self.ctx,x,y)
        self.lib.cairo_rotate(self.ctx,-math.pi/2); self.text(0,0,text,size,align='center')
        self.lib.cairo_restore(self.ctx)


def render(stem,width,height,draw):
    stem = Path(stem); stem.parent.mkdir(parents=True,exist_ok=True)
    lib,path = backend()
    for extension in ['svg','png']:
        target = stem.with_suffix('.'+extension)
        surface = (lib.cairo_svg_surface_create(str(target).encode(),width,height) if extension=='svg'
                   else lib.cairo_image_surface_create(0,width,height))
        context = lib.cairo_create(surface)
        try:
            lib.cairo_set_source_rgb(context,1,1,1); lib.cairo_paint(context)
            draw(Canvas(lib,context))
            if lib.cairo_status(context)!=0:
                raise RuntimeError('Cairo drawing failed')
            if extension=='png' and lib.cairo_surface_write_to_png(surface,str(target).encode())!=0:
                raise RuntimeError('Cairo PNG export failed')
            lib.cairo_surface_finish(surface)
            if lib.cairo_surface_status(surface)!=0:
                raise RuntimeError('Cairo surface export failed')
        finally:
            lib.cairo_destroy(context); lib.cairo_surface_destroy(surface)
    return {'backend':'Cairo SVG/image surfaces through Python ctypes',
            'library':path,'version':lib.cairo_version_string().decode(),'font':'DejaVu Sans'}


def dollar(cents):
    return f'{Decimal(cents)/100:,.2f}'


def ticks(low,high):
    span=high-low
    if span<=0: return [0,1]
    base=10**math.floor(math.log10(span/5))
    step=min((v*base for v in [1,2,5,10]),key=lambda v:abs(span/v-5))
    first=math.floor(low/step)*step; last=math.ceil(high/step)*step
    return [first+i*step for i in range(round((last-first)/step)+1)]


def error_bars(stem,rows,metadata):
    series=['S1','C3']; labels=['A_direct','A_exists','B','C']
    colors=[(.15,.37,.65),(.87,.42,.12)]
    lookup={(r['variant'],r['metric']):r for r in rows}
    values=[r['error_cents']/100 for r in rows if r['error_cents'] is not None]
    marks=ticks(min([0,*values]),max([1,*values]))
    low,high=marks[0],marks[-1]
    def draw(d):
        d.text(42,42,'E1 | Same-metric amount error by implementation',24,bold=True)
        d.text(42,73,'OBS query reproduction; both bars use promotion-consumer totals. Zero error is shown as a dot.',14)
        left,right,top,bottom=120,1130,145,470
        y=lambda value:bottom-(value-low)/(high-low)*(bottom-top)
        for mark in marks:
            d.line([(left,y(mark)),(right,y(mark))],(.88,.9,.92),1)
            d.text(left-12,y(mark)+5,f'{mark:,.2f}',13,align='right')
        d.line([(left,top),(left,bottom),(right,bottom)],width=1.5)
        d.vertical(27,(top+bottom)/2,'Error (source dollars; estimate minus independent oracle)')
        for i,label in enumerate(labels):
            x=240+i*255
            for j,metric in enumerate(series):
                r=lookup[(label,metric)]; xx=x+(j-.5)*64
                value=r['error_cents']
                if value is None:
                    d.text(xx,bottom-12,'BLOCKED',10,align='center')
                elif value==0:
                    d.circle(xx,y(0),4,colors[j]); d.text(xx,y(0)-12,'0.00',12,align='center')
                else:
                    yy=y(value/100); zero=y(0)
                    d.rect(xx-23,min(yy,zero),46,max(1,abs(zero-yy)),colors[j])
                    d.text(xx,yy-12 if value>0 else yy+20,dollar(value),13,align='center',bold=True)
            d.text(x,bottom+33,label,17,align='center')
        for j,label in enumerate(['S1: all retailer receipts','C3: display-record-linked receipts']):
            d.rect(200+j*420,535,18,18,colors[j]); d.text(228+j*420,550,label,14)
        d.text(42,594,f'Oracle: independent O1 ZIP / O2 raw SQL | original transaction rows: {metadata["rows"]:,}',13)
        d.text(42,620,f'Dataset SHA-256: {metadata["zip_sha256"]}',12)
        d.text(42,646,'The two metrics have different legitimate baselines. This is not a company loss estimate.',13)
    return render(stem,1200,675,draw)


def weekly_plot(stem,rows,metadata):
    rows=sorted(rows,key=lambda r:r['WEEK_NO'])
    values=[r['a_direct_error_cents']/100 for r in rows if r['a_direct_error_cents'] is not None]
    marks=ticks(min([0,*values]),max([1,*values]))
    low,high=marks[0],marks[-1]
    def draw(d):
        d.text(42,42,'E1 | Weekly C3 error and original-record coverage',24,bold=True)
        d.text(42,72,'OBS | fixed original weeks; all observed weeks are retained, including empty qualified sets.',14)
        left,right=120,1130
        x=lambda week:left+(week-rows[0]['WEEK_NO'])/max(1,rows[-1]['WEEK_NO']-rows[0]['WEEK_NO'])*(right-left)
        y=lambda value:335-(value-low)/(high-low)*205
        for r in rows:
            if r['matched_rows']==0:
                dx=(right-left)/max(1,len(rows)-1)
                d.rect(x(r['WEEK_NO'])-dx/2,130,dx,205,(.94,.95,.96))
        for mark in marks:
            d.line([(left,y(mark)),(right,y(mark))],(.87,.9,.92),1)
            d.text(left-12,y(mark)+5,f'{mark:,.2f}',13,align='right')
        points=[(x(r['WEEK_NO']),y(r['a_direct_error_cents']/100)) for r in rows if r['a_direct_error_cents'] is not None]
        if points: d.line(points,(.87,.42,.12),2)
        d.line([(left,130),(left,335),(right,335)])
        d.vertical(29,233,'C3 error (source dollars)')
        if values and all(value==0 for value in values):
            d.text(625,184,'Every weekly C3 error is exactly 0.00',16,align='center')
        for mark in [0,25,50,75,100]:
            yy=645-mark/100*205
            d.line([(left,yy),(right,yy)],(.87,.9,.92),1); d.text(left-12,yy+5,str(mark),13,align='right')
        d.line([(left,440),(left,645),(right,645)])
        coverage=[(x(r['WEEK_NO']),645-float(r['coverage_fraction'])*205) for r in rows]
        d.line(coverage,(.15,.37,.65),2)
        d.vertical(29,542,'Matched / all transactions (%)')
        for week in sorted({rows[0]['WEEK_NO'],*range(10,max(10,rows[-1]['WEEK_NO']-3),10),rows[-1]['WEEK_NO']}):
            d.text(x(week),673,week,12,align='center')
        d.text(625,703,'Original WEEK_NO (calendar origin unspecified)',14,align='center')
        d.text(42,741,'Grey top intervals: no matching promotion records. 0% coverage does not establish no promotion.',13)
        d.text(42,767,f'Original rows: {metadata["rows"]:,} | per-week denominator in weekly_data.csv | ZIP {metadata["zip_sha256"][:16]}...',12)
    return render(stem,1200,795,draw)


def detection_figure(stem,detection,metadata):
    def draw(d):
        d.text(42,42,'E2 | Detection boundary on fixed scenarios',25,bold=True)
        d.text(42,75,'Controlled SYN interventions plus one original-input negative control. Unit: scenario.',15)
        cols=[65,245,450,670,890]
        for x,t in zip(cols,['Case / evidence','Truth label','C outcome','Classification','Declared scope']):
            d.text(x,155,t,16,bold=True)
        descriptions={'N00':'OBS + ASM','J01':'SYN: join key omission','M01':'SYN: accepted source swap'}
        for i,r in enumerate(detection['rows']):
            yy=220+i*95
            color=(.9,.96,.92) if r['classification'] in ['TP','TN'] else (.99,.93,.86)
            d.rect(45,yy-38,1110,76,color)
            d.text(cols[0],yy-7,r['case'],19,bold=True); d.text(cols[0],yy+18,descriptions[r['case']],11)
            d.text(cols[1],yy,r['truth'],16)
            d.text(cols[2],yy,'NA (case invalid)' if not r['valid'] else 'blocked' if r['detected'] else 'available',16)
            d.text(cols[3],yy,r['classification'],20,bold=True)
            d.text(cols[4],yy,'covered' if r['covered'] else 'normal control' if r['case']=='N00' else 'outside declared invariants',13)
        counts=detection['broad_counts']
        d.text(42,535,f"Fixed-case counts: TP={counts['TP']}  FN={counts['FN']}  FP={counts['FP']}  TN={counts['TN']}  NA={counts['NA']}",18,bold=True)
        d.text(42,568,f"Positive denominator: {detection['positive_denominator']} | negative denominator: {detection['negative_denominator']} | covered positive: {detection['covered_positive_denominator']}",14)
        d.text(42,604,'M01 explicitly authorizes a changed source version; canonical hash checks remain unchanged.',13)
        d.text(42,630,'This small case set is not an operational incident frequency or general detection-rate estimate.',13)
        d.text(42,656,f'ZIP SHA-256: {metadata["zip_sha256"]}',12)
    return render(stem,1200,685,draw)
