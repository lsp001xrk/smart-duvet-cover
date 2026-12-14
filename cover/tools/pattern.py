"""A4 landscape, top-down millimetres. Page 3 physically sized."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.units import mm
from reportlab.lib.colors import HexColor
import os
folder=Path(__file__).resolve().parents[1]/'docs'
folder.mkdir(exist_ok=True)
for name,font in [('reg','msyh.ttc'),('bold','msyhbd.ttc')]:
    pdfmetrics.registerFont(TTFont(name,str(Path(os.environ.get('WINDIR','C:/Windows'))/'Fonts'/font),subfontIndex=0))
pdf=canvas.Canvas(str(folder/'assembly.pdf'),pagesize=(297*mm,210*mm))
pdf.setTitle('可拆卸式智能感知被套 · 打样与接线图 1.1')
navy='#143654';teal='#087468';muted='#4a657a';line='#b6cdd9';ice='#edf5f9';leaf='#e1f4ed';yellow='#fff0cf';orange='#a3481d';white='#ffffff'
def text(x,y,s,pt=10,col=navy,b=False,align='left'):
    pdf.setFont('bold' if b else 'reg',pt);pdf.setFillColor(HexColor(col))
    {'left':pdf.drawString,'mid':pdf.drawCentredString,'right':pdf.drawRightString}[align](x*mm,(210-y)*mm,s)
def box(x,y,w,h,fill=ice,stroke=None,rad=1):
    pdf.setLineWidth(.65)
    if fill:pdf.setFillColor(HexColor(fill))
    if stroke:pdf.setStrokeColor(HexColor(stroke))
    pdf.roundRect(x*mm,(210-y-h)*mm,w*mm,h*mm,rad*mm,fill=int(bool(fill)),stroke=int(bool(stroke)))
def ln(x,y,u,v,col=line,w=.8,dash=False):
    pdf.setStrokeColor(HexColor(col));pdf.setLineWidth(w)
    if dash:pdf.setDash(3,3)
    pdf.line(x*mm,(210-y)*mm,u*mm,(210-v)*mm);pdf.setDash()
def dot(x,y,r,col=teal):
    pdf.setFillColor(HexColor(col));pdf.circle(x*mm,(210-y)*mm,r*mm,fill=1,stroke=0)
def title(n,t,sub):
    text(13,15,t,18,navy,True);text(284,14,'CoverLab    /    1.1     ·     '+str(n)+' / 4',10,teal,True,'right')
    text(13,23,sub,9.3,muted);ln(13,27,284,27)
def done():
    ln(13,193,284,193);text(13,200,'可拆卸式智能感知被套   /   单人实验样机    ·    仅供台架与清醒短测',8.6,muted)
    text(284,200,'单位 mm     ·     A4 横向',8.6,muted,False,'right');pdf.showPage()
def dotlabel(x,y,name,fill=teal):
    dot(x,y,4.5,fill);text(x,y+1.1,name,7.1,white,True,'mid')
def note(x,y,main,lines):
    text(x,y,main,12,teal,True)
    for i,s in enumerate(lines):text(x,y+7+i*6,s,9.4)
title(1,'内衬位置与拆装','成品被套 1500 × 2000。被头朝上，按从被芯侧俯视亲肤面内层的方向标左右。图中坐标均为成品尺寸。')
# Overall layout 1:15
x0,y0=21,42
box(x0,y0,100,2000/15,ice,navy,3)
text(71,37,'被头   /   1500',10,navy,True,'mid')
box(57,46,28,64,leaf,teal)
ln(71,42,71,110,muted,.65,True)
ln(71,137,71,175,muted,.65,True)
ln(21,74,59,74,teal,3)
box(12,70,8,8,navy)
for i,y in enumerate([54,74,94]):
    ln(59,y,83,y,teal,1.5)
    for x in [65,77]:dot(x,y,1.8)
    for x in [60.3,81.7]:dot(x,y,1.5,orange)
    text(89,y+1.3,['胸   180','髋   480','膝   780'][i],9)
for x in [58,84]:
    for y in [47,74,109]:box(x-1,y-1,2,2,navy)
text(30,69,'左侧出线',8.5,teal);text(71,119,'内衬 420 × 960',10,navy,True,'mid')
text(71,130,'上边距 60　左边距 540',9,muted,False,'mid')
text(71,183,'向脚端   /   2000',10,navy,True,'mid')
note(134,38,'剖面与固定顺序',[])
for i,(s,c) in enumerate([('被套外层',ice),('可替换被芯',yellow),('可抽出内衬，软袋与线束朝向被芯',leaf),('亲肤面布层，温度探头隔一层薄布',ice)]):
    box(134,43+i*10,147,8.6,c);text(138,48.8+i*10,s,9.5,navy,i==2)
text(207.5,89,'人体一侧',9,muted,False,'mid')
note(134,103,'裁剪与定位',[
 '内衬按四边各留 10 折边裁成 440 × 980，折边后 420 × 960。',
 '沿两长边各设 3 处软布定位袢，位置距衬顶 20、420、940。',
 '将正反面和被头做异色标记，防止拆洗后装反。'])
note(134,137,'装配与取出',[
 '三排线束贴衬左侧收拢，沿髋排从被套左侧的软布通道引出。',
 '采集盒固定在床侧，接头留在套外。不得在颈部附近留线圈。',
 '断电后拔下三排接头。打开侧缝拉链及贯通布道，解除六处固定，',
 '将内衬和全部电子件一起取出，确认被套内无电子件再清洗。'])
text(134,180,'图例　绿色为加速度计，橙色为温度探头，深色为定位点。',8.8,muted)
done()
title(2,'采集盒接线与三个相同的分支','ESP32-C3-DevKitM-1，3.3 V 逻辑，全系统共地。每个通道只接一排，三块 ADS1115 均装在床侧盒内。')
box(13,37,52,36,ice,navy);text(39,46,'ESP32-C3',12,navy,True,'mid')
text(39,55,'GPIO4  SDA',10,teal,True,'mid');text(39,63,'GPIO5  SCL',10,teal,True,'mid')
ln(65,54,81,54,teal,2);box(81,37,56,36,leaf,teal)
text(109,46,'TCA9548A   0x70',11,navy,True,'mid')
text(109,55,'A0/A1/A2 接地',9,navy,False,'mid');text(109,63,'RESET 拉高',9,navy,False,'mid')
for i in range(3):
    y=40+i*15;ln(137,y,160,y,teal,1.3);text(148,y-1.8,'CH'+str(i),8.5,teal,True,'mid')
    box(160,y-6,123,12,ice)
    text(164,y+1.3,['胸   S02 / S03','髋   S06 / S07','膝   S10 / S11'][i],9.7,navy,True)
    text(213,y+1.3,'+  ADS1115（ADDR 接地，0x48）',9)
ln(13,82,284,82)
note(13,93,'每排一个带防呆的 7 针插头',[])
for i,(a,b) in enumerate([('1   3V3','两枚加速度计电源及 CS'),('2   GND','传感器和三个电阻下端共地'),('3   SDA','接本通道 SDn，分到左右节点'),('4   SCL','接本通道 SCn，分到左右节点'),('5   TL','左 NTC 信号，盒内接 AIN0'),('6   TR','右 NTC 信号，盒内接 AIN1'),('7   RS','拉伸带信号，盒内接 AIN2')]):
    y=98+i*8.5;box(13,y,112,8,ice if i%2==0 else white)
    text(17,y+5.5,a,9.2,teal,True);text(45,y+5.5,b,9.2)
text(13,166,'左侧 SA0 接地为 0x18，右侧接 3V3 为 0x19。',9.6)
text(13,174,'每个通道仅挂本排的两枚 LIS2DW12 和一块 ADC。',9.3)
text(13,182,'AIN3 在盒内接 3V3 测分压供电，不占线束引脚。',9.3)
note(138,93,'三个模拟通道各用一套分压',[])
text(149,105,'3V3',9,teal,True,'mid');ln(149,107,149,111,navy)
box(144,111,10,13,white,navy,0);text(158,119,'Rref（盒内）',9.4);ln(149,124,149,135,navy)
dot(149,130,1.2);ln(149,130,208,130,teal,1.5);box(208,123,73,14,leaf,teal)
text(244,132,'AIN0 / AIN1 / AIN2',10,teal,True,'mid')
box(144,135,10,12,white,navy,0);text(158,143,'NTC 或拉伸带（内衬）',9.4)
ln(149,147,149,151,navy);ln(144,151,154,151,navy);text(149,157,'GND',8.6,navy,False,'mid')
text(138,166,'温度支路用 10 kΩ、1% 上拉和 10 kΩ B3950 NTC。',9.4)
text(138,174,'拉伸支路按平放阻值选相近的上拉电阻，先用万用表测量。',9.4)
text(138,182,'每个模拟输入对地加 100 nF。复核模块上拉和长线波形。',9.4)
done()
title(3,'半排原尺寸定位纸样','打印选 A4 横向、实际大小 100%，关闭适应纸张。先核对 100 mm 校验线。纸样只标中心、锚点和边界，不含缝份。')
for sign,y in [(-1,65),(1,130)]:
    x=253.5 if sign<0 else 43.5
    box(43.5,y-23,210,46,None,navy,0)
    ln(43.5,y,253.5,y,muted,.65,True)
    text(148.5,y-27,'左半排   /   右端对中线' if sign<0 else '右半排   /   左端对中线',10,teal,True,'mid')
    for u,cap in [(0,'内衬中线'),(210,'内衬外边')]:
        xx=x+sign*u
        ln(xx,y-4,xx,y+4,navy,1.6)
        text(xx,y+31,cap,9,navy,True,'mid')
    for dist,label,col in [(60,'拉伸锚点',teal),(90,'加速度计',navy),(160,'温度探头',orange)]:
        xx=x+sign*dist;ln(xx,y-6,xx,y+6,col,1);ln(xx-5,y,xx+5,y,col,1)
        pdf.setStrokeColor(HexColor(col));pdf.circle(xx*mm,(210-y)*mm,3*mm,stroke=1,fill=0)
        text(xx,y-10,label,9,col,True,'mid');text(xx,y+13,'距中线 '+str(dist),9,col,False,'mid')
    ln(x,y,x+sign*60,y,teal,1.6)
ln(16,177,116,177,navy,1.1)
for i in range(11):ln(16+i*10,177,16+i*10,172 if i%5==0 else 174,navy)
text(66,185,'100 mm 校验线　允许偏差 ± 0.5 mm',9,navy,True,'mid')
text(131,172,'在衬顶以下 120、420、720 画三条行线，分别套印两张半排纸样。',9.4)
text(131,180,'十字中心转印到内衬。先固定无源布袋和锚点，再装传感器及线束。',9.4)
text(131,188,'两锚点间距 120。只固定拉伸带两端，中段与线束留活动余量。',9.4)
done()
title(4,'首次实验记录单','每换一床被芯、重装内衬或移动传感器，另填一张。以下为建议流程，空白栏用于记录实测数据。')
for x,s,w in [(13,'日期',35),(73,'样机编号',40),(139,'被芯类型',45),(211,'环境温度',48)]:
    text(x,39,s,10);ln(x+20,40,x+20+w,40,muted)
text(13,54,'先做无人台架检查',13,teal,True)
for i,s in enumerate(['六枚平铺朝向一致，水平时 Z 约为 +1 g','六个温度探头逐个温热，左右通道无互换','三条拉伸带单独拉动并放松，阻值变化可复现','连续采样 2 分钟，核对丢帧、无效帧和校验错误']):
    x=13+139*(i%2);y=64+10*(i//2);box(x,y-3.6,4,4,None,navy,.3);text(x+7,y,s,9.7)
text(13,90,'记录动作开始时间，再对照实验台输出',13,teal,True)
columns=[13,90,130,177,222,284]
for r,items in enumerate([('试验项目','起始时刻','人工真值','算法输出','误差或说明'),('展开静置 20 秒标定','','','',''),('盖住三排并等待升温','','','',''),('仰卧转左侧，保持 15 秒','','','',''),('仅拉被子，人或假人不动','','','',''),('掀开膝区，记录降温时延','','','',''),('全部掀开，记录姿势停报时刻','','','',''),('拆下再装回，重复一次','','','','')]):
    y=96+r*9.7
    box(13,y,271,9.7,navy if not r else ice if r%2 else white,None,0)
    for j,s in enumerate(items):
        text(columns[j]+3,y+6.4,s,9.5,white if not r else navy,not r)
        if r:ln(columns[j],y,columns[j],y+9.7)
    if r:ln(284,y,284,y+9.7)
ln(13,173.6,284,173.6)
text(13,184,'有人试验只限清醒成人、旁人看护、隔离电池和无线采集。禁止边充边用、无人整夜试睡或带电子件清洗。',10,orange,True)
done();pdf.save()
