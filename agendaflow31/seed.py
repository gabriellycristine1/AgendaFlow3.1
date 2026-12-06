import app, secrets
from datetime import timedelta
with app.db() as c:
    if c.execute('SELECT count(*) FROM bookings').fetchone()[0]: raise SystemExit('Banco já contém reservas; nenhuma alteração.')
    for i in range(24):
        d=app.now().date()-timedelta(days=i//2+1)
        if d.weekday()==6: continue
        s=i%4+1;p=i%3+1;t='10:00' if i%2==0 else '14:00'; service=c.execute('SELECT * FROM services WHERE id=?',(s,)).fetchone(); end=(app.datetime.fromisoformat(d.isoformat()+'T'+t)+timedelta(minutes=service['minutes'])).strftime('%H:%M')
        c.execute('INSERT INTO bookings(service,staff,name,phone,day,start,end,price,status,token) VALUES(?,?,?,?,?,?,?,?,?,?)',(s,p,['Ana Demo','Julia Demo','Clara Demo'][i%3],f'9200000000{i%3}',d.isoformat(),t,end,service['price'],'Cancelado' if i%7==0 else 'Concluído',secrets.token_urlsafe(18)))
