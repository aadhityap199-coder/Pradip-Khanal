import os, sqlite3
from datetime import date
from flask import Flask, g, jsonify, render_template, request
app=Flask(__name__)
app.config['DATABASE']=os.path.join(app.root_path,'business.db')
def db():
 if 'db' not in g:
  g.db=sqlite3.connect(app.config['DATABASE']); g.db.row_factory=sqlite3.Row; g.db.execute('PRAGMA foreign_keys=ON')
 return g.db
@app.teardown_appcontext
def close_db(_e=None):
 c=g.pop('db',None)
 if c: c.close()
def initialize():
 c=sqlite3.connect(app.config['DATABASE']); c.execute('PRAGMA foreign_keys=ON')
 c.executescript('''
 CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,name TEXT NOT NULL,phone TEXT DEFAULT '',email TEXT DEFAULT '',address TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT NOT NULL,sku TEXT NOT NULL UNIQUE,category TEXT DEFAULT 'Aluminium',unit TEXT DEFAULT 'piece',price REAL NOT NULL CHECK(price>=0),stock REAL NOT NULL DEFAULT 0 CHECK(stock>=0));
 CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY,invoice TEXT UNIQUE NOT NULL,customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE RESTRICT,product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE RESTRICT,sale_date TEXT NOT NULL,quantity REAL NOT NULL CHECK(quantity>0),unit_price REAL NOT NULL CHECK(unit_price>=0),total REAL NOT NULL CHECK(total>=0),notes TEXT DEFAULT '');
 CREATE TABLE IF NOT EXISTS expenses(id INTEGER PRIMARY KEY,title TEXT NOT NULL,category TEXT NOT NULL,amount REAL NOT NULL CHECK(amount>0),expense_date TEXT NOT NULL,notes TEXT DEFAULT '');
 CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY,sale_id INTEGER NOT NULL REFERENCES sales(id) ON DELETE RESTRICT,amount REAL NOT NULL CHECK(amount>0),payment_date TEXT NOT NULL,method TEXT NOT NULL DEFAULT 'Cash',notes TEXT DEFAULT '');''')
 if c.execute('SELECT COUNT(*) FROM customers').fetchone()[0]==0:
  c.executemany('INSERT INTO customers(name,phone,email,address) VALUES(?,?,?,?)',[('Himalayan Build Co.','+977 9812345678','accounts@himalayanbuild.example','Kathmandu'),('Everest Fabricators','+977 9801234567','office@everestfab.example','Lalitpur'),('Valley Glass & Aluminium','+977 9841234567','hello@valleyglass.example','Bhaktapur')])
  c.executemany('INSERT INTO products(name,sku,category,unit,price,stock) VALUES(?,?,?,?,?,?)',[('Aluminium Profile 2 inch','AL-200','Profiles','length',1850,120),('Sliding Window Frame','AL-310','Window systems','set',7400,38),('Aluminium Sheet 2mm','AL-420','Sheets','sheet',3250,64),('Door Handle Satin','HD-110','Hardware','piece',650,210),('Glass Bead 12mm','AL-525','Accessories','length',390,300)])
  cust=c.execute('SELECT id FROM customers ORDER BY id').fetchall(); prod=c.execute('SELECT id FROM products ORDER BY id').fetchall(); d=date.today().isoformat()
  c.executemany('INSERT INTO sales(invoice,customer_id,product_id,sale_date,quantity,unit_price,total) VALUES(?,?,?,?,?,?,?)',[('INV-26001',cust[0][0],prod[0][0],d,18,1850,33300),('INV-26002',cust[1][0],prod[1][0],d,3,7400,22200)])
  c.execute('INSERT INTO payments(sale_id,amount,payment_date,method) VALUES(?,?,?,?)',(1,20000,d,'Bank transfer'))
  c.executemany('INSERT INTO expenses(title,category,amount,expense_date) VALUES(?,?,?,?)',[('Workshop electricity','Utilities',6800,d),('Delivery fuel','Transport',2400,d)])
 c.commit(); c.close()
def err(m,s=400): return jsonify(error=m),s
def data(required=(),numbers=None):
 d=request.get_json(silent=True) or {}
 for k in required:
  if not str(d.get(k,'')).strip(): raise ValueError(k.replace('_',' ').capitalize()+' is required.')
 for k,minimum in (numbers or {}).items():
  try:d[k]=float(d[k])
  except (TypeError,ValueError):raise ValueError(k.replace('_',' ').capitalize()+' must be a number.')
  if d[k]<minimum:raise ValueError(k.replace('_',' ').capitalize()+f' must be at least {minimum}.')
 return d
def write(sql,v):
 c=db(); x=c.execute(sql,v); c.commit(); return x.lastrowid
@app.get('/')
def home():return render_template('index.html')
@app.get('/api/dashboard')
def dashboard():
 c=db(); sales=c.execute('SELECT COALESCE(SUM(total),0) FROM sales').fetchone()[0]; expenses=c.execute('SELECT COALESCE(SUM(amount),0) FROM expenses').fetchone()[0]; outstanding=c.execute('SELECT COALESCE(SUM(s.total-COALESCE(p.paid,0)),0) FROM sales s LEFT JOIN (SELECT sale_id,SUM(amount) paid FROM payments GROUP BY sale_id) p ON p.sale_id=s.id').fetchone()[0]; month=date.today().strftime('%Y-%m'); ms=c.execute("SELECT COALESCE(SUM(total),0) FROM sales WHERE substr(sale_date,1,7)=?",(month,)).fetchone()[0]
 recent=c.execute('SELECT s.id,s.invoice,s.sale_date,s.total,c.name customer,pr.name product,COALESCE(p.paid,0) paid FROM sales s JOIN customers c ON c.id=s.customer_id JOIN products pr ON pr.id=s.product_id LEFT JOIN (SELECT sale_id,SUM(amount) paid FROM payments GROUP BY sale_id) p ON p.sale_id=s.id ORDER BY s.id DESC LIMIT 6').fetchall()
 return jsonify(sales=sales,expenses=expenses,outstanding=outstanding,month_sales=ms,recent=[dict(r) for r in recent])
@app.get('/api/<entity>')
def listing(entity):
 q=request.args.get('q','').strip(); like=f'%{q}%'; c=db(); queries={
 'products':('SELECT * FROM products WHERE name LIKE ? OR sku LIKE ? OR category LIKE ? ORDER BY id DESC',(like,)*3),
 'customers':('SELECT * FROM customers WHERE name LIKE ? OR phone LIKE ? OR email LIKE ? ORDER BY id DESC',(like,)*3),
 'expenses':('SELECT * FROM expenses WHERE title LIKE ? OR category LIKE ? OR notes LIKE ? ORDER BY expense_date DESC,id DESC',(like,)*3),
 'sales':('SELECT s.*,c.name customer,pr.name product,COALESCE(p.paid,0) paid,s.total-COALESCE(p.paid,0) due FROM sales s JOIN customers c ON c.id=s.customer_id JOIN products pr ON pr.id=s.product_id LEFT JOIN (SELECT sale_id,SUM(amount) paid FROM payments GROUP BY sale_id) p ON p.sale_id=s.id WHERE s.invoice LIKE ? OR c.name LIKE ? OR pr.name LIKE ? ORDER BY s.sale_date DESC,s.id DESC',(like,)*3),
 'payments':('SELECT p.*,s.invoice,c.name customer FROM payments p JOIN sales s ON s.id=p.sale_id JOIN customers c ON c.id=s.customer_id WHERE s.invoice LIKE ? OR c.name LIKE ? OR p.method LIKE ? ORDER BY p.payment_date DESC,p.id DESC',(like,)*3)}
 if entity not in queries:return err('Record type not found.',404)
 sql,v=queries[entity]; return jsonify([dict(r) for r in c.execute(sql,v).fetchall()])
@app.post('/api/products')
def add_product():
 try:
  d=data(('name','sku'),{'price':0,'stock':0}); i=write('INSERT INTO products(name,sku,category,unit,price,stock) VALUES(?,?,?,?,?,?)',(d['name'].strip(),d['sku'].strip(),d.get('category','Aluminium'),d.get('unit','piece'),d['price'],d['stock']));return jsonify(id=i),201
 except ValueError as e:return err(str(e))
 except sqlite3.IntegrityError:return err('That SKU is already in use.')
@app.put('/api/products/<int:i>')
def edit_product(i):
 try:
  d=data(('name','sku'),{'price':0,'stock':0});write('UPDATE products SET name=?,sku=?,category=?,unit=?,price=?,stock=? WHERE id=?',(d['name'].strip(),d['sku'].strip(),d.get('category','Aluminium'),d.get('unit','piece'),d['price'],d['stock'],i));return jsonify(ok=True)
 except ValueError as e:return err(str(e))
 except sqlite3.IntegrityError:return err('That SKU is already in use.')
@app.delete('/api/products/<int:i>')
def del_product(i):
 try:write('DELETE FROM products WHERE id=?',(i,));return jsonify(ok=True)
 except sqlite3.IntegrityError:return err('This product is linked to a sale; set its stock to zero.',409)
@app.post('/api/customers')
def add_customer():
 try:
  d=data(('name',));i=write('INSERT INTO customers(name,phone,email,address) VALUES(?,?,?,?)',(d['name'].strip(),d.get('phone','').strip(),d.get('email','').strip(),d.get('address','').strip()));return jsonify(id=i),201
 except ValueError as e:return err(str(e))
@app.put('/api/customers/<int:i>')
def edit_customer(i):
 try:
  d=data(('name',));write('UPDATE customers SET name=?,phone=?,email=?,address=? WHERE id=?',(d['name'].strip(),d.get('phone',''),d.get('email',''),d.get('address',''),i));return jsonify(ok=True)
 except ValueError as e:return err(str(e))
@app.delete('/api/customers/<int:i>')
def del_customer(i):
 try:write('DELETE FROM customers WHERE id=?',(i,));return jsonify(ok=True)
 except sqlite3.IntegrityError:return err('This customer has sales and cannot be deleted.',409)
@app.post('/api/sales')
def add_sale():
 try:
  d=data(('customer_id','product_id','sale_date'),{'quantity':0.000001,'unit_price':0});c=db();p=c.execute('SELECT stock FROM products WHERE id=?',(d['product_id'],)).fetchone()
  if not p:return err('Choose an existing product.')
  if not c.execute('SELECT id FROM customers WHERE id=?',(d['customer_id'],)).fetchone():return err('Choose an existing customer.')
  if p['stock']<d['quantity']:return err('Quantity is greater than current stock.')
  total=round(d['quantity']*d['unit_price'],2); n=c.execute('SELECT COALESCE(MAX(id),0)+1 FROM sales').fetchone()[0];invoice='INV-'+date.today().strftime('%y%m%d')+'-'+str(n).zfill(3)
  c.execute('INSERT INTO sales(invoice,customer_id,product_id,sale_date,quantity,unit_price,total,notes) VALUES(?,?,?,?,?,?,?,?)',(invoice,d['customer_id'],d['product_id'],d['sale_date'],d['quantity'],d['unit_price'],total,d.get('notes','')));c.execute('UPDATE products SET stock=stock-? WHERE id=?',(d['quantity'],d['product_id']));c.commit();return jsonify(invoice=invoice,total=total),201
 except ValueError as e:return err(str(e))
@app.post('/api/expenses')
def add_expense():
 try:
  d=data(('title','category','expense_date'),{'amount':0.01});i=write('INSERT INTO expenses(title,category,amount,expense_date,notes) VALUES(?,?,?,?,?)',(d['title'].strip(),d['category'].strip(),d['amount'],d['expense_date'],d.get('notes','')));return jsonify(id=i),201
 except ValueError as e:return err(str(e))
@app.delete('/api/expenses/<int:i>')
def del_expense(i):write('DELETE FROM expenses WHERE id=?',(i,));return jsonify(ok=True)
@app.post('/api/payments')
def add_payment():
 try:
  d=data(('sale_id','payment_date'),{'amount':0.01});c=db();sale=c.execute('SELECT s.total-COALESCE(SUM(p.amount),0) due FROM sales s LEFT JOIN payments p ON p.sale_id=s.id WHERE s.id=? GROUP BY s.id',(d['sale_id'],)).fetchone()
  if not sale:return err('Choose an existing invoice.')
  if d['amount']>sale['due']+0.001:return err('Payment cannot exceed the remaining balance.')
  i=write('INSERT INTO payments(sale_id,amount,payment_date,method,notes) VALUES(?,?,?,?,?)',(d['sale_id'],d['amount'],d['payment_date'],d.get('method','Cash'),d.get('notes','')));return jsonify(id=i),201
 except ValueError as e:return err(str(e))
@app.delete('/api/payments/<int:i>')
def del_payment(i):write('DELETE FROM payments WHERE id=?',(i,));return jsonify(ok=True)
@app.get('/api/options')
def options():
 c=db(); customers=c.execute('SELECT id,name FROM customers ORDER BY name').fetchall();products=c.execute('SELECT id,name,sku,price,stock,unit FROM products ORDER BY name').fetchall();sales=c.execute('SELECT s.id,s.invoice,c.name customer,s.total-COALESCE(p.paid,0) due FROM sales s JOIN customers c ON c.id=s.customer_id LEFT JOIN (SELECT sale_id,SUM(amount) paid FROM payments GROUP BY sale_id) p ON p.sale_id=s.id WHERE s.total-COALESCE(p.paid,0)>0.005 ORDER BY s.id DESC').fetchall();return jsonify(customers=[dict(x) for x in customers],products=[dict(x) for x in products],sales=[dict(x) for x in sales])
initialize()
if __name__=='__main__':app.run(debug=True)
