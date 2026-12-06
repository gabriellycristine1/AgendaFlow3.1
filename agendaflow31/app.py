import os, secrets, sqlite3
from datetime import datetime, date, timedelta
from pathlib import Path
from io import BytesIO
from flask import send_file
from zoneinfo import ZoneInfo
TZ=ZoneInfo("America/Manaus")
def now(): return datetime.now(TZ).replace(tzinfo=None)
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__)
app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
DB=Path(os.environ.get('AGENDA_DB',str(Path(__file__).with_name('agenda.db'))))
if os.environ.get('APP_ENV')=='production':
    if not os.environ.get('SECRET_KEY') or not os.environ.get('ADMIN_PASSWORD'): raise RuntimeError('Configure SECRET_KEY e ADMIN_PASSWORD')
    app.config['SESSION_COOKIE_SECURE']=True
import re
def normalize_phone(value): return re.sub(r'\D','',value)
@app.template_filter('brdate')
def brdate(v): return date.fromisoformat(v).strftime('%d/%m/%Y')
@app.after_request
def headers(response):
    response.headers['X-Content-Type-Options']='nosniff'; response.headers['X-Frame-Options']='DENY'; response.headers['Referrer-Policy']='same-origin'
    if request.path.startswith(('/admin','/reservation','/export','/api/calendar')): response.headers['Cache-Control']='no-store'
    return response
def db():
    c=sqlite3.connect(DB, timeout=10); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def init():
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY,name TEXT NOT NULL,minutes INTEGER NOT NULL,price INTEGER NOT NULL,active INTEGER DEFAULT 1); CREATE TABLE IF NOT EXISTS staff(id INTEGER PRIMARY KEY,name TEXT NOT NULL,active INTEGER DEFAULT 1,opening TEXT DEFAULT '09:00',closing TEXT DEFAULT '18:00'); CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY,service INTEGER REFERENCES services(id),staff INTEGER REFERENCES staff(id),name TEXT,phone TEXT,day TEXT,start TEXT,end TEXT,price INTEGER,status TEXT DEFAULT 'Pendente'); CREATE TABLE IF NOT EXISTS admin(id INTEGER PRIMARY KEY,password TEXT);''')
        if not c.execute('SELECT 1 FROM admin').fetchone():
            c.execute('INSERT INTO admin VALUES(1,?)',(generate_password_hash(os.environ.get('ADMIN_PASSWORD','AgendaDemo123!')),))
            c.executemany('INSERT INTO services(name,minutes,price) VALUES(?,?,?)',[('Design de sobrancelhas',30,4500),('Manicure e pedicure',60,8000),('Corte feminino',60,9000),('Hidratação capilar',90,12000)])
            c.executemany('INSERT INTO staff(name) VALUES(?)',[('Mariana',),('Camila',),('Beatriz',)])
init()
with db() as c:
    c.executescript("""CREATE TABLE IF NOT EXISTS specialties(staff INTEGER REFERENCES staff(id), service INTEGER REFERENCES services(id), PRIMARY KEY(staff,service)); CREATE TABLE IF NOT EXISTS blocks(id INTEGER PRIMARY KEY, staff INTEGER REFERENCES staff(id), day TEXT, start TEXT, end TEXT); CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);""")
    if not c.execute("SELECT 1 FROM settings WHERE key='specialties_initialized'").fetchone():
        c.execute('INSERT OR IGNORE INTO specialties SELECT staff.id,services.id FROM staff CROSS JOIN services')
        c.execute("INSERT INTO settings VALUES('specialties_initialized','1')")
with db() as c:
    if 'token' not in [r[1] for r in c.execute('PRAGMA table_info(bookings)')]: c.execute('ALTER TABLE bookings ADD COLUMN token TEXT')
    for r in c.execute('SELECT id FROM bookings WHERE token IS NULL').fetchall(): c.execute('UPDATE bookings SET token=? WHERE id=?',(secrets.token_urlsafe(18),r['id']))
    c.execute('CREATE UNIQUE INDEX IF NOT EXISTS booking_token ON bookings(token)')
@app.before_request
def csrf():
    if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
    if request.method=='POST' and not secrets.compare_digest(session['csrf'],request.form.get('csrf','')): abort(400)
@app.template_filter('money')
def money(v): return 'R$ '+f'{v/100:,.2f}'.replace(',','X').replace('.',',').replace('X','.')
def available(c,s,p,d,exclude=None):
    service=c.execute('SELECT * FROM services WHERE id=? AND active=1',(s,)).fetchone(); staff=c.execute('SELECT * FROM staff WHERE id=? AND active=1',(p,)).fetchone()
    try: day=date.fromisoformat(d)
    except ValueError: return []
    if not service or not staff or not c.execute("SELECT 1 FROM specialties WHERE staff=? AND service=?",(p,s)).fetchone() or day<now().date() or day>now().date()+timedelta(days=90) or day.weekday()==6: return []
    t=datetime.fromisoformat(d+'T'+staff['opening']); close=datetime.fromisoformat(d+'T'+staff['closing']); duration=timedelta(minutes=service['minutes']); result=[]
    booked=c.execute("SELECT start,end FROM bookings WHERE staff=? AND day=? AND status!='Cancelado' AND id!=?",(p,d,exclude or -1)).fetchall() + c.execute("SELECT start,end FROM blocks WHERE staff=? AND day=?",(p,d)).fetchall()
    while t+duration<=close:
        a=t.strftime('%H:%M'); b=(t+duration).strftime('%H:%M')
        if t>now() and not any(a<x['end'] and b>x['start'] for x in booked): result.append(a)
        t+=timedelta(minutes=30)
    return result
@app.get('/api/slots')
def slots():
    with db() as c: return jsonify(available(c,request.args.get('service'),request.args.get('staff'),request.args.get('day','')))
@app.route('/',methods=['GET','POST'])
def home():
    with db() as c:
        if request.method=='POST':
            token=create_booking(c,request.form)
            if not token: flash('Confira os dados ou escolha outro horário.'); return redirect('/')
            return redirect(url_for('reservation',token=token))
        return render_template('home.html',services=c.execute('SELECT * FROM services WHERE active=1').fetchall(),staff=c.execute('SELECT * FROM staff WHERE active=1').fetchall(),today=now().date().isoformat(), specialties=c.execute('SELECT * FROM specialties').fetchall())
def create_booking(c,f,status='Pendente'):
    s,p,d,t=[f.get(k,'') for k in ('service','staff','day','start')]; name=f.get('name','').strip(); phone=normalize_phone(f.get('phone','')); c.execute('BEGIN IMMEDIATE')
    if len(name)<2 or len(name)>100 or len(phone) not in (10,11) or t not in available(c,s,p,d): return None
    service=c.execute('SELECT * FROM services WHERE id=?',(s,)).fetchone(); end=(datetime.fromisoformat(d+'T'+t)+timedelta(minutes=service['minutes'])).strftime('%H:%M'); token=secrets.token_urlsafe(18)
    c.execute('INSERT INTO bookings(service,staff,name,phone,day,start,end,price,status,token) VALUES(?,?,?,?,?,?,?,?,?,?)',(s,p,name,phone,d,t,end,service['price'],status,token)); return token
@app.route('/lookup',methods=['GET','POST'])
def lookup():
    if request.method=='POST':
        return redirect(url_for('reservation',token=request.form.get('token','').strip()))
    return render_template('reservation.html',booking=None)
@app.route('/reservation/<token>',methods=['GET','POST'])
def reservation(token):
    with db() as c:
        r=c.execute('SELECT b.*,s.name service_name,p.name staff_name FROM bookings b JOIN services s ON s.id=b.service JOIN staff p ON p.id=b.staff WHERE token=?',(token,)).fetchone()
        if not r: abort(404)
        if request.method=='POST':
            c.execute("UPDATE bookings SET status='Cancelado' WHERE token=? AND status IN ('Pendente','Confirmado') AND day||'T'||start>?",(token,now().isoformat(timespec='minutes'))); return redirect(url_for('reservation',token=token))
        return render_template('reservation.html',booking=r)
def protected(fn):
    @wraps(fn)
    def wrapped(*a,**kw):
        if not session.get('admin'): return redirect(url_for('login'))
        return fn(*a,**kw)
    return wrapped
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        with db() as c: ok=check_password_hash(c.execute('SELECT password FROM admin').fetchone()[0],request.form.get('password',''))
        if ok: session.clear(); session['admin']=True; return redirect('/admin')
        flash('Senha incorreta.')
    return render_template('login.html')
@app.post('/logout')
def logout(): session.clear(); return redirect('/')
@app.post('/manual')
@protected
def manual():
    with db() as c: token=create_booking(c,request.form,'Confirmado')
    flash('Reserva criada.' if token else 'Dados inválidos ou horário indisponível.')
    return redirect(url_for('admin',page='agenda',day=request.form.get('day')))
@app.get('/admin')
@protected
def admin():
    day=request.args.get('day',now().date().isoformat())
    try: selected=date.fromisoformat(day)
    except ValueError: abort(400)
    page=request.args.get('page','overview')
    if page not in ('overview','agenda','clients','services','staff','reports','settings'): abort(404)
    mode=request.args.get('mode','day')
    first=selected if mode!='week' else selected-timedelta(days=selected.weekday())
    last=first+timedelta(days=6) if mode=='week' else first
    if page=='reports' or mode=='month':
        first=selected.replace(day=1); last=(first.replace(day=28)+timedelta(days=4)).replace(day=1)-timedelta(days=1)
    with db() as c:
        rows=c.execute('SELECT b.*,s.name service_name,p.name staff_name FROM bookings b JOIN services s ON s.id=b.service JOIN staff p ON p.id=b.staff WHERE day BETWEEN ? AND ? ORDER BY day,start',(first.isoformat(),last.isoformat())).fetchall()
        rows=[r for r in rows if all(not request.args.get(k) or str(r[k])==request.args[k] for k in ('staff','service','status'))]
        valid=[r for r in rows if r['status']!='Cancelado']
        monday=selected-timedelta(days=selected.weekday()); week=[(monday+timedelta(days=i)).isoformat() for i in range(7)]
        counts=[c.execute("SELECT count(*) FROM bookings WHERE day=? AND status!='Cancelado'",(d,)).fetchone()[0] for d in week]
        clients=c.execute('SELECT phone, max(name) name,count(*) total,max(day) latest FROM bookings GROUP BY phone ORDER BY name').fetchall()
        q=request.args.get('q','').casefold(); clients=[r for r in clients if q in r['name'].casefold() or q in r['phone']]
        history=c.execute('SELECT b.*,s.name service_name FROM bookings b JOIN services s ON s.id=b.service WHERE phone=? ORDER BY day DESC',(request.args.get('phone',''),)).fetchall()
        return render_template('admin3.html',analytics=analytics(c,selected),page=page,mode=mode,rows=rows,day=day,total=len(valid),confirmed=sum(r['status']=='Confirmado' for r in valid),pending=sum(r['status']=='Pendente' for r in valid),revenue=sum(r['price'] for r in valid),realized=sum(r['price'] for r in valid if r['status']=='Concluído'),services=c.execute('SELECT * FROM services').fetchall(),staff=c.execute('SELECT * FROM staff').fetchall(),specialties=[(r['staff'],r['service']) for r in c.execute('SELECT * FROM specialties')],blocks=c.execute('SELECT b.*,p.name FROM blocks b JOIN staff p ON p.id=b.staff ORDER BY day').fetchall(),clients=clients,history=history,counts=counts,peak=max(counts+[1]))
def analytics(c,selected):
    first=selected.replace(day=1); last=(first.replace(day=28)+timedelta(days=4)).replace(day=1); rows=c.execute('SELECT b.*,s.name service_name,p.name staff_name FROM bookings b JOIN services s ON s.id=b.service JOIN staff p ON p.id=b.staff WHERE day>=? AND day<?',(first.isoformat(),last.isoformat())).fetchall()
    from collections import Counter
    valid=[r for r in rows if r['status']!='Cancelado']; done=[r for r in valid if r['status']=='Concluído']; minutes=lambda a,b: (datetime.strptime(b,'%H:%M')-datetime.strptime(a,'%H:%M')).total_seconds()/60
    capacity=0; d=first
    staff=c.execute('SELECT * FROM staff WHERE active=1').fetchall()
    while d<last:
        if d.weekday()!=6:
            for p in staff:
                a,b=p['opening'],p['closing']; intervals=[]
                for block in c.execute('SELECT start,end FROM blocks WHERE staff=? AND day=?',(p['id'],d.isoformat())):
                    x,y=max(a,block['start']),min(b,block['end'])
                    if x<y: intervals.append((x,y))
                merged=[]
                for x,y in sorted(intervals):
                    if merged and x<=merged[-1][1]: merged[-1]=(merged[-1][0],max(y,merged[-1][1]))
                    else: merged.append((x,y))
                capacity+=minutes(a,b)-sum(minutes(x,y) for x,y in merged)
        d+=timedelta(days=1)
    return dict(cancel=round(100*(len(rows)-len(valid))/len(rows),1) if rows else 0,occupancy=round(100*sum(minutes(r['start'],r['end']) for r in valid)/capacity,1) if capacity else 0,services=Counter(r['service_name'] for r in valid).most_common(),staff=Counter(r['staff_name'] for r in valid).most_common(),daily=[sum(r['price'] for r in done if r['day']==(first+timedelta(days=i)).isoformat()) for i in range((last-first).days)])
@app.post('/specialties/<int:id>')
@protected
def specialties(id):
    with db() as c:
        c.execute('DELETE FROM specialties WHERE staff=?',(id,))
        c.executemany('INSERT INTO specialties VALUES(?,?)',[(id,int(x)) for x in request.form.getlist('service')])
    return redirect('/admin?page=staff')
@app.post('/blocks')
@protected
def blocks():
    f=request.form
    try:
        date.fromisoformat(f['day']); datetime.strptime(f['start'],'%H:%M'); datetime.strptime(f['end'],'%H:%M')
        if f['start']>=f['end']: raise ValueError()
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute("SELECT 1 FROM bookings WHERE staff=? AND day=? AND start<? AND end>? AND status!='Cancelado'",(f['staff'],f['day'],f['end'],f['start'])).fetchone(): raise ValueError()
            c.execute('INSERT INTO blocks(staff,day,start,end) VALUES(?,?,?,?)',(f['staff'],f['day'],f['start'],f['end']))
    except (ValueError,sqlite3.IntegrityError): flash('Intervalo inválido ou conflitante.')
    return redirect('/admin?page=staff')
@app.post('/blocks/<int:id>/delete')
@protected
def delete_block(id):
    with db() as c: c.execute('DELETE FROM blocks WHERE id=?',(id,))
    return redirect('/admin?page=staff')
@app.post('/reschedule/<int:id>')
@protected
def reschedule(id):
    f=request.form
    with db() as c:
        c.execute('BEGIN IMMEDIATE'); r=c.execute("SELECT * FROM bookings WHERE id=? AND status IN ('Pendente','Confirmado')",(id,)).fetchone()
        if r and f['start'] in available(c,r['service'],r['staff'],f['day'],id):
            duration=datetime.strptime(r['end'],'%H:%M')-datetime.strptime(r['start'],'%H:%M')
            current=c.execute('SELECT minutes FROM services WHERE id=?',(r['service'],)).fetchone()[0]
            if duration!=timedelta(minutes=current): flash('Duração do serviço mudou; crie nova reserva.')
            else:
                end=(datetime.fromisoformat(f['day']+'T'+f['start'])+duration).strftime('%H:%M'); c.execute('UPDATE bookings SET day=?,start=?,end=? WHERE id=?',(f['day'],f['start'],end,id)); flash('Reserva reagendada.')
        else: flash('Horário indisponível.')
    return redirect(url_for('admin',page='agenda',day=f['day']))
@app.post('/status/<int:id>')
@protected
def status(id):
    value=request.form.get('status');
    if value not in ('Confirmado','Cancelado','Concluído'): abort(400)
    with db() as c: c.execute("UPDATE bookings SET status=? WHERE id=? AND status!='Cancelado'",(value,id))
    return redirect(url_for('admin',page='agenda',day=request.form.get('day')))
@app.post('/manage/<kind>')
@protected
def manage(kind):
    f=request.form; name=f.get('name','').strip(); ident=f.get('id'); active=int(f.get('active')=='1')
    try:
        if not name or len(name)>100: raise ValueError()
        with db() as c:
            if kind=='services':
                from decimal import Decimal
                minutes=int(f['minutes']); price=int(Decimal(f['price'].replace(',','.'))*100)
                if not 15<=minutes<=480 or not 0<=price<=10000000: raise ValueError()
                if ident: c.execute('UPDATE services SET name=?,minutes=?,price=?,active=? WHERE id=?',(name,minutes,price,active,ident))
                else: c.execute('INSERT INTO services(name,minutes,price,active) VALUES(?,?,?,?)',(name,minutes,price,active))
            elif kind=='staff':
                a,b=f['opening'],f['closing']; datetime.strptime(a,'%H:%M'); datetime.strptime(b,'%H:%M')
                if a>=b: raise ValueError()
                if ident: c.execute('UPDATE staff SET name=?,opening=?,closing=?,active=? WHERE id=?',(name,a,b,active,ident))
                else: c.execute('INSERT INTO staff(name,opening,closing,active) VALUES(?,?,?,?)',(name,a,b,active))
            else: abort(404)
        flash('Cadastro salvo.')
    except (ValueError,ArithmeticError,KeyError): flash('Dados inválidos.')
    return redirect(url_for('admin',page=kind))
@app.get('/api/calendar')
@protected
def calendar():
    with db() as c:
        rows=c.execute("SELECT b.*,s.name service_name FROM bookings b JOIN services s ON s.id=b.service WHERE status!='Cancelado'").fetchall()
        return jsonify([dict(title=r['service_name']+' · '+r['status'],start=r['day']+'T'+r['start'],end=r['day']+'T'+r['end'],url=url_for('admin',page='agenda',day=r['day'])) for r in rows])
@app.get('/export')
@protected
def export():
    from openpyxl import Workbook
    w=Workbook(); sheet=w.active; sheet.title='Agendamentos'; sheet.append(['Data','Início','Fim','Cliente','Serviço','Profissional','Status','Valor (R$)'])
    with db() as c:
        for r in c.execute('SELECT b.*,s.name service_name,p.name staff_name FROM bookings b JOIN services s ON s.id=b.service JOIN staff p ON p.id=b.staff WHERE day=? ORDER BY start',(request.args.get('day',now().date().isoformat()),)):
            sheet.append([r['day'],r['start'],r['end'],r['name'],r['service_name'],r['staff_name'],r['status'],r['price']/100])
            for cell in sheet[sheet.max_row]:
                if isinstance(cell.value,str): cell.data_type='s'
            sheet.cell(sheet.max_row,8).number_format='"R$" #,##0.00'
    out=BytesIO(); w.save(out); out.seek(0); return send_file(out,download_name='agenda.xlsx',as_attachment=True)
@app.get('/export/pdf')
@protected
def export_pdf():
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from xml.sax.saxutils import escape
    out=BytesIO(); styles=getSampleStyleSheet(); day=request.args.get('day',now().date().isoformat()); data=[['Hora','Cliente','Serviço','Status','Valor']]
    with db() as c:
        for r in c.execute('SELECT b.*,s.name service_name FROM bookings b JOIN services s ON s.id=b.service WHERE day=? ORDER BY start',(day,)):
            data.append([Paragraph(escape(str(x)),styles['BodyText']) for x in (r['start'],r['name'],r['service_name'],r['status'],money(r['price']))])
    table=Table(data,colWidths=[45,115,135,75,75],repeatRows=1); table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#80506D')),('TEXTCOLOR',(0,0),(-1,0),colors.white),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),8)])); SimpleDocTemplate(out).build([Paragraph('AgendaFlow · '+escape(day),styles['Title']),Spacer(1,16),table]); out.seek(0); return send_file(out,download_name='agenda.pdf',as_attachment=True)
if __name__=='__main__': app.run()
