from datetime import timedelta
import app
import pytest

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app,'DB',tmp_path/'test.db')
    app.init()
    with app.db() as c: c.execute('ALTER TABLE bookings ADD COLUMN token TEXT')
    with app.db() as c:
        c.executescript('CREATE TABLE specialties(staff INTEGER, service INTEGER); CREATE TABLE blocks(id INTEGER PRIMARY KEY,staff INTEGER,day TEXT,start TEXT,end TEXT); INSERT INTO specialties VALUES(1,1);')
    return app.app.test_client()

def test_pages(client):
    assert client.get('/').status_code==200
    assert client.get('/admin').status_code==302
    with client.session_transaction() as s: s['admin']=True
    for page in ['overview','agenda','clients','services','staff','reports','settings']:
        assert client.get('/admin?page='+page).status_code==200

def test_conflicts(client):
    day=app.now().date()+timedelta(days=2)
    if day.weekday()==6: day+=timedelta(days=1)
    d=day.isoformat()
    with app.db() as c:
        assert '09:00' in app.available(c,1,1,d)
        assert app.available(c,2,1,d)==[]
        c.execute('INSERT INTO blocks(staff,day,start,end) VALUES(?,?,?,?)',(1,d,'09:00','10:00'))
        assert '09:00' not in app.available(c,1,1,d)
        c.execute('INSERT INTO bookings(service,staff,day,start,end,price) VALUES(1,1,?,?,?,4500)',(d,'10:00','10:30'))
        assert '10:00' not in app.available(c,1,1,d)
