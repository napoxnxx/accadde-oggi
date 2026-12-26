import cairocffi as cairo, math
H=lambda s:tuple(int(s[i:i+2],16)/255 for i in (0,2,4))
VERDE,VERDE2,CARTA,OMBRA,SCURO=H("262E24"),H("56634C"),H("E9E8DA"),H("8C947F"),H("3A4236")
FANGO,FANGO2,FANGO3=H("6A4A31"),H("41291A"),H("8A5A36")
def _cupola(c,k=0.0):
    c.new_path(); c.move_to(-0.385-k*.35,0.080)
    c.curve_to(-0.405-k,-0.150-k*.5,-0.255-k*.6,-0.365-k,0.005,-0.368-k)
    c.curve_to(0.250+k*.6,-0.365-k,0.392+k,-0.165-k*.5,0.385+k*.35,0.080); c.close_path()
def _falda(c):
    c.new_path(); c.move_to(-0.392,0.040)
    c.curve_to(-0.15,0.075,0.15,0.075,0.392,0.040)
    c.curve_to(0.455,0.048,0.520,0.080,0.548,0.122); c.curve_to(0.556,0.142,0.540,0.150,0.515,0.146)
    c.curve_to(0.30,0.118,-0.16,0.128,-0.49,0.222); c.curve_to(-0.525,0.232,-0.548,0.216,-0.540,0.190)
    c.curve_to(-0.520,0.120,-0.462,0.056,-0.392,0.040); c.close_path()
def elmetto(c,cx,cy,s,ruota):
    c.save(); c.translate(cx,cy); c.rotate(math.radians(ruota)); c.scale(s,s)
    # cresta: una lama sottile sulla linea di mezzo, che si assottiglia davanti e dietro
    c.new_path(); c.move_to(-0.300,-0.225); c.curve_to(-0.250,-0.345,-0.130,-0.432,0.010,-0.436)
    c.curve_to(0.150,-0.438,0.262,-0.362,0.318,-0.235); c.curve_to(0.24,-0.33,0.12,-0.36,0.0,-0.355); c.curve_to(-0.12,-0.355,-0.22,-0.32,-0.300,-0.225); c.close_path()
    c.set_source_rgb(*SCURO); c.set_line_width(0.022); c.set_line_join(cairo.LINE_JOIN_ROUND); c.stroke_preserve()
    g=cairo.LinearGradient(-0.25,-0.42,0.30,-0.25); g.add_color_stop_rgb(0,*CARTA); g.add_color_stop_rgb(1,*OMBRA); c.set_source(g); c.fill()
    _cupola(c,0.012); c.set_source_rgb(*SCURO); c.fill()
    _cupola(c); g=cairo.LinearGradient(-0.36,-0.20,0.36,0.02); g.add_color_stop_rgb(0,*OMBRA); g.add_color_stop_rgb(.30,*CARTA); g.add_color_stop_rgb(.48,*CARTA); g.add_color_stop_rgb(1,*OMBRA); c.set_source(g); c.fill()
    _falda(c); c.set_source_rgb(*SCURO); c.set_line_width(0.024); c.stroke_preserve(); g=cairo.LinearGradient(-0.5,0.15,0.55,0.10); g.add_color_stop_rgb(0,*OMBRA); g.add_color_stop_rgb(.35,*CARTA); g.add_color_stop_rgb(.55,*CARTA); g.add_color_stop_rgb(1,*OMBRA); c.set_source(g); c.fill()
    c.restore()
def onda(c,n,punti,y0):
    c.new_path(); c.move_to(-10,n+10); c.line_to(-10,punti[0][1]*n); px,py=0,punti[0][1]*n; c.line_to(px,py)
    for x,y in punti[1:]:
        x,y=x*n,y*n; m=(px+x)/2; c.curve_to(m,py,m,y,x,y); px,py=x,y
    c.line_to(n+10,py); c.line_to(n+10,n+10); c.close_path()
def goccia(c,x,y,r,a):
    c.save(); c.translate(x,y); c.rotate(a); c.new_path(); c.move_to(0,-r*2.1); c.curve_to(r*.35,-r*1.0,r,-r*.55,r,0); c.arc(0,0,r,0,math.pi); c.curve_to(-r,-r*.55,-r*.35,-r*1.0,0,-r*2.1); c.close_path(); c.restore()
def disegna(c,n):
    g=cairo.RadialGradient(n*.5,n*.36,n*.05,n*.5,n*.42,n*.70); g.add_color_stop_rgb(0,*VERDE2); g.add_color_stop_rgb(1,*VERDE); c.set_source(g); c.paint()
    onda(c,n,[(0,.640),(.16,.605),(.33,.660),(.55,.610),(.76,.655),(1,.615)],0); c.set_source_rgb(*FANGO2); c.fill()
    elmetto(c,n*.503,n*.522,n*.79,-11)
    onda(c,n,[(0,.735),(.10,.700),(.20,.665),(.27,.712),(.36,.690),(.46,.735),(.57,.700),(.67,.725),(.75,.672),(.84,.690),(1,.660)],0); c.set_source_rgb(*FANGO); c.fill()
    onda(c,n,[(0,.840),(.22,.800),(.45,.850),(.70,.805),(1,.835)],0); c.set_source_rgb(*FANGO2); c.fill()
    for x,y,r,a in [(.205,.585,.016,-.5),(.150,.520,.010,-.6),(.835,.555,.015,.45),(.885,.485,.009,.6),(.300,.600,.009,-.2),(.735,.590,.009,.3)]:
        goccia(c,x*n,y*n,r*n,a); c.set_source_rgb(*FANGO); c.fill()
def logo(n,file):
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,n,n); disegna(cairo.Context(s),n); s.write_to_png(file)
if __name__=="__main__":
    logo(1024,"logo.png"); logo(98,"logo98.png")
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,1024+260,1024); c=cairo.Context(s); c.set_source_rgb(1,1,1); c.paint()
    a=cairo.ImageSurface.create_from_png("logo.png"); c.set_source_surface(a,0,0); c.paint()
    b=cairo.ImageSurface.create_from_png("logo98.png")
    for X,Y,k in ((1024+71,71,1),(1024+90,300,.41),(1024+60,420,1.5)):
        c.save(); c.translate(X,Y); c.scale(k,k); c.new_path(); c.arc(49,49,49,0,6.3); c.clip(); c.set_source_surface(b,0,0); c.paint(); c.restore()
    s.write_to_png("vista.png")
