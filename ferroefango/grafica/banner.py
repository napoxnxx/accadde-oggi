import cairocffi as cairo, math, random
from marchio import *
W,Hh=2560,1440
s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,Hh); c=cairo.Context(s)
g=cairo.LinearGradient(0,380,0,1000); g.add_color_stop_rgb(0,*H("1F261E")); g.add_color_stop_rgb(.55,*H("4B5843")); g.add_color_stop_rgb(1,*H("5C6950")); c.set_source(g); c.paint()
g=cairo.RadialGradient(1280,760,80,1280,760,1250); g.add_color_stop_rgba(0,*H("7C8967"),.55); g.add_color_stop_rgba(1,*H("7C8967"),0); c.set_source(g); c.paint()
R=random.Random(4)
def terreno(y0,amp,col,seme):
    r=random.Random(seme); c.new_path(); c.move_to(-20,Hh+20); x=-20; y=y0; c.line_to(x,y)
    while x<W+20:
        nx=x+r.uniform(90,230); ny=y0+r.uniform(-amp,amp); m=(x+nx)/2; c.curve_to(m,y,m,ny,nx,ny); x,y=nx,ny
    c.line_to(W+20,Hh+20); c.close_path(); c.set_source_rgb(*col); c.fill()
terreno(842,16,H("353F30"),2)
# reticolati: pali storti e filo spinato
def palo(x,y,h,inc,col):
    c.save(); c.translate(x,y); c.rotate(math.radians(inc)); c.rectangle(-5,-h,10,h+40); c.set_source_rgb(*col); c.fill(); c.restore()
    return x+math.sin(math.radians(inc))*h, y-math.cos(math.radians(inc))*h
def filo(a,b,cala,col,sp=2.4):
    c.new_path(); c.move_to(*a); mx,my=(a[0]+b[0])/2,(a[1]+b[1])/2+cala; c.curve_to(a[0]+(mx-a[0])*.6,my,b[0]-(b[0]-mx)*.6,my,*b); c.set_source_rgb(*col); c.set_line_width(sp); c.stroke()
    n=int(abs(b[0]-a[0])/34)
    for i in range(1,n):
        t=i/n; x=(1-t)**3*a[0]+3*(1-t)**2*t*(a[0]+(mx-a[0])*.6)+3*(1-t)*t*t*(b[0]-(b[0]-mx)*.6)+t**3*b[0]; y=(1-t)**3*a[1]+3*(1-t)**2*t*my+3*(1-t)*t*t*my+t**3*b[1]
        for d in (-1,1): c.move_to(x-6,y-6*d); c.line_to(x+6,y+6*d)
        c.set_line_width(2); c.stroke()
col=H("161B15"); cime=[]
x=-60
while x<W+80:
    inc=R.uniform(-11,11); h=R.uniform(120,165)
    cime.append((x,inc,h,palo(x,880,h,inc,col) if x<600 or x>1950 else None)); x+=R.uniform(150,235)
for (x1,i1,h1,a),(x2,i2,h2,b) in zip(cime,cime[1:]):
    if x2>600 and x1<1950: continue
    for k in (0.04,0.40,0.74):
        p=(x1+math.sin(math.radians(i1))*h1*(1-k),880-math.cos(math.radians(i1))*h1*(1-k)); q=(x2+math.sin(math.radians(i2))*h2*(1-k),880-math.cos(math.radians(i2))*h2*(1-k)); filo(p,q,R.uniform(6,18),col)
terreno(868,12,H("41291A"),5)
# scritta
c.select_font_face("Anton"); 
def testo(t,x,y,dim,col,font="Anton",sp=0,om=True,peso=cairo.FONT_WEIGHT_NORMAL):
    c.select_font_face(font,cairo.FONT_SLANT_NORMAL,peso); c.set_font_size(dim); 
    if sp==0:
        if om: c.move_to(x+6,y+7); c.set_source_rgba(0,0,0,.55); c.show_text(t)
        c.move_to(x,y); c.set_source_rgb(*col); c.show_text(t); return c.text_extents(t)[4]
    X=x
    for ch in t: 
        if om: c.move_to(X+3,y+3); c.set_source_rgba(0,0,0,.6); c.show_text(ch)
        c.move_to(X,y); c.set_source_rgb(*col); c.show_text(ch); X+=c.text_extents(ch)[4]+sp
    return X-x
L=testo("FERRO E FANGO",925,752,194,H("F1E8D0"))
testo("STORIE VERE DI UOMINI E MACCHINE",930,829,60,H("E3B76A"),"Barlow Condensed",3.6,True,cairo.FONT_WEIGHT_BOLD)
print("larghezza titolo",L)
elmetto(c,716,742,400,-11)
terreno(905,14,H("6A4A31"),9); terreno(985,16,H("41291A"),12); terreno(1130,18,H("2C1B11"),15)
for x,y,r,a in [(545,770,9,-.5),(520,715,6,-.6),(918,672,6,.5),(610,835,8,-.2),(890,830,7,.3)]: goccia(c,x,y,r,a); c.set_source_rgb(*FANGO); c.fill()
s.write_to_png("banner.png")
