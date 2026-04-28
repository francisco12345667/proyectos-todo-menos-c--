# -------------------------------
# VentaSmart - Prototipo PyQt5
# Single-file para comercialización inicial
# Requisitos opcionales: PyQt5, reportlab, matplotlib, openpyxl
# -------------------------------
import sys, os, sqlite3, json, csv, binascii, secrets, hashlib
from datetime import datetime, date, timedelta

# Seguridad: PBKDF2
def hash_password(password: str, salt: bytes=None):
    if salt is None:
        salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200_000)
    return binascii.hexlify(salt).decode(), binascii.hexlify(dk).decode()

def verify_password(salt_hex, hash_hex, password):
    salt = binascii.unhexlify(salt_hex)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt, 200_000)
    return binascii.hexlify(dk).decode() == hash_hex

# Optional libs
try:
    from PyQt5 import QtWidgets, QtCore, QtGui
    PYQT_AVAILABLE = True
except Exception:
    PYQT_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
    REPORTLAB_AVAILABLE = True
except Exception:
    REPORTLAB_AVAILABLE = False

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except Exception:
    OPENPYXL_AVAILABLE = False

# Database helper
class DB:
    def __init__(self, fn="ventas_pro.db"):
        self.fn = fn
        self.conn = sqlite3.connect(self.fn, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self):
        c = self.conn.cursor()
        c.execute('''
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE, salt TEXT, passhash TEXT, role TEXT, created_at TEXT
        )''')
        c.execute('''
        CREATE TABLE IF NOT EXISTS productos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE, nombre TEXT, descripcion TEXT, precio REAL, costo REAL,
            stock INTEGER, stock_minimo INTEGER, created_at TEXT, updated_at TEXT
        )''')
        c.execute('''
        CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT, telefono TEXT, email TEXT, direccion TEXT, created_at TEXT
        )''')
        c.execute('''
        CREATE TABLE IF NOT EXISTS ventas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            factura TEXT UNIQUE, cliente_id INTEGER, vendedor_id INTEGER, total REAL,
            impuestos REAL, descuento REAL, created_at TEXT
        )''')
        c.execute('''
        CREATE TABLE IF NOT EXISTS venta_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER, producto_id INTEGER, cantidad INTEGER, precio_unitario REAL, subtotal REAL
        )''')
        self.conn.commit()
        # default admin
        c.execute("SELECT COUNT(*) as c FROM usuarios")
        if c.fetchone()['c'] == 0:
            salt, h = hash_password("admin")
            now = datetime.now().isoformat()
            c.execute("INSERT INTO usuarios (username, salt, passhash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                      ("admin", salt, h, "admin", now))
            self.conn.commit()
            print("[INFO] Usuario admin/admin creado (cámbialo)")

    # User helpers
    def get_user(self, username):
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM usuarios WHERE username = ?", (username,))
        r = cur.fetchone()
        return dict(r) if r else None

    def add_user(self, username, password, role="vendedor"):
        salt, h = hash_password(password)
        now = datetime.now().isoformat()
        c = self.conn.cursor()
        c.execute("INSERT INTO usuarios (username, salt, passhash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                  (username, salt, h, role, now))
        self.conn.commit()

    # Product CRUD
    def add_product(self, codigo, nombre, descripcion, precio, costo, stock, stockmin):
        now = datetime.now().isoformat()
        c = self.conn.cursor()
        c.execute('''INSERT INTO productos (codigo,nombre,descripcion,precio,costo,stock,stock_minimo,created_at,updated_at)
                     VALUES (?,?,?,?,?,?,?,?,?)''',(codigo,nombre,descripcion,precio,costo,stock,stockmin,now,now))
        self.conn.commit()

    def list_products(self):
        c = self.conn.cursor()
        c.execute("SELECT * FROM productos ORDER BY nombre")
        return [dict(r) for r in c.fetchall()]

    def find_products(self, term):
        c = self.conn.cursor()
        like = f"%{term}%"
        c.execute("SELECT * FROM productos WHERE nombre LIKE ? OR codigo LIKE ? ORDER BY nombre", (like,like))
        return [dict(r) for r in c.fetchall()]

    # clients
    def list_clients(self):
        c = self.conn.cursor()
        c.execute("SELECT * FROM clientes ORDER BY nombre")
        return [dict(r) for r in c.fetchall()]

    def add_client(self, nombre, telefono="", email="", dirc=""):
        now = datetime.now().isoformat()
        c = self.conn.cursor()
        c.execute("INSERT INTO clientes (nombre, telefono, email, direccion, created_at) VALUES (?, ?, ?, ?, ?)",
                  (nombre, telefono, email, dirc, now))
        self.conn.commit()

    # sales
    def next_factura(self):
        c = self.conn.cursor()
        c.execute("SELECT factura FROM ventas ORDER BY id DESC LIMIT 1")
        r = c.fetchone()
        if not r:
            return f"F-{datetime.now().year}-0001"
        last = r['factura']
        try:
            parts = last.split("-")
            num = int(parts[-1]) + 1
            return f"F-{datetime.now().year}-{num:04d}"
        except:
            return f"F-{datetime.now().year}-0001"

    def register_sale(self, items, cliente_id, vendedor_id, impuestos_pct=0.0, descuento=0.0):
        now = datetime.now().isoformat()
        factura = self.next_factura()
        subtotal = sum(i['cantidad']*i['precio_unitario'] for i in items)
        impuestos = subtotal * impuestos_pct / 100.0
        total = subtotal + impuestos - descuento
        c = self.conn.cursor()
        c.execute("INSERT INTO ventas (factura, cliente_id, vendedor_id, total, impuestos, descuento, created_at) VALUES (?,?,?,?,?,?,?)",
                  (factura, cliente_id, vendedor_id, total, impuestos, descuento, now))
        vid = c.lastrowid
        for it in items:
            sub = it['cantidad']*it['precio_unitario']
            c.execute("INSERT INTO venta_items (venta_id,producto_id,cantidad,precio_unitario,subtotal) VALUES (?,?,?,?,?)",
                      (vid, it['producto_id'], it['cantidad'], it['precio_unitario'], sub))
            c.execute("UPDATE productos SET stock = stock - ? WHERE id = ?", (it['cantidad'], it['producto_id']))
        self.conn.commit()
        return vid, factura, total

    def get_sale(self, vid):
        c = self.conn.cursor()
        c.execute("SELECT * FROM ventas WHERE id = ?", (vid,))
        v = c.fetchone()
        c.execute("SELECT vi.*, p.nombre FROM venta_items vi JOIN productos p ON vi.producto_id = p.id WHERE vi.venta_id = ?", (vid,))
        items = [dict(r) for r in c.fetchall()]
        return dict(v) if v else None, items

# Minimal PyQt GUI (si PyQt5 no disponible, cae en modo consola)
if not PYQT_AVAILABLE:
    print("PyQt5 no instalado. Instala PyQt5 para usar la interfaz gráfica.")
    print("Requisitos sugeridos: pip install PyQt5 reportlab openpyxl matplotlib")
    sys.exit(1)

from PyQt5.QtWidgets import (QApplication, QMainWindow, QWidget, QLabel, QLineEdit, QPushButton,
                             QVBoxLayout, QHBoxLayout, QMessageBox, QListWidget, QTreeWidget, QTreeWidgetItem,
                             QFormLayout, QSpinBox, QDoubleSpinBox, QComboBox, QFileDialog)
from PyQt5.QtCore import Qt

class LoginDialog(QtWidgets.QDialog):
    def __init__(self, db:DB):
        super().__init__()
        self.db = db
        self.setWindowTitle("Login - VentaSmart")
        self.setFixedSize(320,160)
        layout = QFormLayout()
        self.user = QLineEdit()
        self.pwd = QLineEdit()
        self.pwd.setEchoMode(QLineEdit.Password)
        layout.addRow("Usuario:", self.user)
        layout.addRow("Contraseña:", self.pwd)
        btn = QPushButton("Entrar")
        btn.clicked.connect(self.do_login)
        layout.addRow(btn)
        self.setLayout(layout)
        self.auth_user = None

    def do_login(self):
        username = self.user.text().strip()
        pwd = self.pwd.text().strip()
        if not username or not pwd:
            QMessageBox.warning(self, "Login", "Ingrese usuario y contraseña")
            return
        u = self.db.get_user(username)
        if not u:
            QMessageBox.critical(self, "Login", "Usuario no existe")
            return
        if verify_password(u['salt'], u['passhash'], pwd):
            self.auth_user = u
            self.accept()
        else:
            QMessageBox.critical(self, "Login", "Contraseña incorrecta")

class MainWindow(QMainWindow):
    def __init__(self, db:DB, user):
        super().__init__()
        self.db = db
        self.user = user
        self.setWindowTitle("VentaSmart - Dashboard")
        self.resize(1100,700)
        self._build_ui()

    def _build_ui(self):
        # central widget with tabs
        tabs = QtWidgets.QTabWidget()
        tabs.addTab(self.tab_inventory(), "Inventario")
        tabs.addTab(self.tab_sales(), "Ventas")
        tabs.addTab(self.tab_reports(), "Reportes")
        tabs.addTab(self.tab_config(), "Configuración")
        self.setCentralWidget(tabs)

    def tab_inventory(self):
        w = QWidget()
        hl = QHBoxLayout()
        left = QVBoxLayout()
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Buscar producto por nombre o código")
        left.addWidget(self.search_input)
        bsearch = QPushButton("Buscar")
        bsearch.clicked.connect(self.on_search)
        left.addWidget(bsearch)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["ID","Código","Nombre","Precio","Stock"])
        left.addWidget(self.tree)
        btns = QHBoxLayout()
        btn_add = QPushButton("Agregar producto")
        btn_add.clicked.connect(self.add_product_dialog)
        btns.addWidget(btn_add)
        btn_refresh = QPushButton("Refrescar")
        btn_refresh.clicked.connect(self.refresh_products)
        btns.addWidget(btn_refresh)
        left.addLayout(btns)
        hl.addLayout(left,4)

        right = QVBoxLayout()
        right.addWidget(QLabel("Formulario rápido"))
        self.f_code = QLineEdit()
        self.f_name = QLineEdit()
        self.f_price = QDoubleSpinBox(); self.f_price.setMaximum(1_000_000); self.f_price.setDecimals(2)
        self.f_stock = QSpinBox(); self.f_stock.setMaximum(100000)
        form = QFormLayout()
        form.addRow("Código:", self.f_code)
        form.addRow("Nombre:", self.f_name)
        form.addRow("Precio:", self.f_price)
        form.addRow("Stock:", self.f_stock)
        right.addLayout(form)
        btn_quick = QPushButton("Agregar/Actualizar")
        btn_quick.clicked.connect(self.quick_add)
        right.addWidget(btn_quick)
        hl.addLayout(right,2)
        w.setLayout(hl)
        self.refresh_products()
        return w

    def on_search(self):
        term = self.search_input.text().strip()
        self.tree.clear()
        items = self.db.find_products(term) if term else self.db.list_products()
        for p in items:
            it = QTreeWidgetItem([str(p['id']), p.get('codigo') or "", p['nombre'], f"{p['precio']:.2f}", str(p['stock'])])
            self.tree.addTopLevelItem(it)

    def refresh_products(self):
        self.tree.clear()
        for p in self.db.list_products():
            it = QTreeWidgetItem([str(p['id']), p.get('codigo') or "", p['nombre'], f"{p['precio']:.2f}", str(p['stock'])])
            self.tree.addTopLevelItem(it)

    def add_product_dialog(self):
        dlg = QtWidgets.QDialog(self)
        dlg.setWindowTitle("Agregar producto")
        dlg.setFixedSize(400,300)
        layout = QFormLayout()
        code = QLineEdit()
        name = QLineEdit()
        desc = QLineEdit()
        price = QDoubleSpinBox(); price.setMaximum(1_000_000); price.setDecimals(2)
        cost = QDoubleSpinBox(); cost.setMaximum(1_000_000); cost.setDecimals(2)
        stock = QSpinBox(); stock.setMaximum(100000)
        stockmin = QSpinBox(); stockmin.setMaximum(100000)
        layout.addRow("Código:", code)
        layout.addRow("Nombre:", name)
        layout.addRow("Descripción:", desc)
        layout.addRow("Precio:", price)
        layout.addRow("Costo:", cost)
        layout.addRow("Stock:", stock)
        layout.addRow("Stock mínimo:", stockmin)
        btn = QPushButton("Guardar")
        def save():
            try:
                self.db.add_product(code.text().strip() or None, name.text().strip(), desc.text().strip(), float(price.value()), float(cost.value()), int(stock.value()), int(stockmin.value()))
                QMessageBox.information(self, "OK", "Producto agregado")
                dlg.accept()
                self.refresh_products()
            except Exception as e:
                QMessageBox.critical(self, "Error", str(e))
        btn.clicked.connect(save)
        layout.addRow(btn)
        dlg.setLayout(layout)
        dlg.exec_()

    def quick_add(self):
        code = self.f_code.text().strip() or None
        name = self.f_name.text().strip()
        price = float(self.f_price.value())
        stock = int(self.f_stock.value())
        if not name:
            QMessageBox.warning(self, "Validación", "Nombre requerido")
            return
        try:
            self.db.add_product(code, name, "", price, 0.0, stock, 1)
            QMessageBox.information(self, "OK", "Producto agregado")
            self.refresh_products()
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def tab_sales(self):
        w = QWidget()
        hl = QHBoxLayout()
        left = QVBoxLayout()
        left.addWidget(QLabel("Carrito"))
        self.cart_list = QTreeWidget()
        self.cart_list.setHeaderLabels(["ProductoID","Nombre","Cantidad","Precio","Subtotal"])
        left.addWidget(self.cart_list)
        add_box = QHBoxLayout()
        self.prod_search = QLineEdit()
        self.prod_search.setPlaceholderText("Buscar producto")
        add_box.addWidget(self.prod_search)
        btn_add = QPushButton("Agregar")
        btn_add.clicked.connect(self.add_to_cart)
        add_box.addWidget(btn_add)
        left.addLayout(add_box)
        btn_remove = QPushButton("Eliminar seleccionado")
        btn_remove.clicked.connect(self.remove_cart_item)
        left.addWidget(btn_remove)
        hl.addLayout(left,5)

        right = QVBoxLayout()
        right.addWidget(QLabel("Cliente"))
        self.client_combo = QComboBox()
        self.reload_clients()
        right.addWidget(self.client_combo)
        btn_new_client = QPushButton("Nuevo cliente")
        btn_new_client.clicked.connect(self.new_client)
        right.addWidget(btn_new_client)
        right.addWidget(QLabel("Impuestos (%)"))
        self.taxes = QDoubleSpinBox(); self.taxes.setDecimals(2); self.taxes.setValue(0.0)
        right.addWidget(self.taxes)
        right.addWidget(QLabel("Descuento (monto)"))
        self.discount = QDoubleSpinBox(); self.discount.setDecimals(2)
        right.addWidget(self.discount)
        btn_sale = QPushButton("Registrar Venta")
        btn_sale.clicked.connect(self.register_sale)
        right.addWidget(btn_sale)
        hl.addLayout(right,3)
        w.setLayout(hl)
        return w

    def reload_clients(self):
        self.client_combo.clear()
        for c in self.db.list_clients():
            self.client_combo.addItem(c['nombre'], c['id'])

    def new_client(self):
        text, ok = QtWidgets.QInputDialog.getText(self, "Nuevo cliente", "Nombre")
        if ok and text.strip():
            self.db.add_client(text.strip())
            self.reload_clients()

    def add_to_cart(self):
        term = self.prod_search.text().strip()
        if not term:
            QMessageBox.warning(self, "Agregar", "Ingrese búsqueda")
            return
        found = self.db.find_products(term)
        if not found:
            QMessageBox.information(self, "Buscar", "No encontrado")
            return
        p = found[0]
        qty, ok = QtWidgets.QInputDialog.getInt(self, "Cantidad", f"Cantidad para {p['nombre']}", 1, 1, 100000)
        if not ok:
            return
        subtotal = round(qty * p['precio'],2)
        it = QTreeWidgetItem([str(p['id']), p['nombre'], str(qty), f"{p['precio']:.2f}", f"{subtotal:.2f}"])
        self.cart_list.addTopLevelItem(it)

    def remove_cart_item(self):
        for it in self.cart_list.selectedItems():
            idx = self.cart_list.indexOfTopLevelItem(it)
            self.cart_list.takeTopLevelItem(idx)

    def register_sale(self):
        items = []
        for i in range(self.cart_list.topLevelItemCount()):
            it = self.cart_list.topLevelItem(i)
            items.append({'producto_id': int(it.text(0)), 'cantidad': int(it.text(2)), 'precio_unitario': float(it.text(3))})
        if not items:
            QMessageBox.warning(self, "Venta", "Carrito vacío")
            return
        cliente_id = self.client_combo.currentData()
        impuesto = float(self.taxes.value())
        descuento = float(self.discount.value())
        vid, factura, total = self.db.register_sale(items, cliente_id, self.user['id'], impuesto, descuento)
        QMessageBox.information(self, "Venta registrada", f"ID: {vid}  Factura: {factura}  Total: {total:.2f}")
        # generar PDF factura
        try:
            self.generate_invoice_pdf(vid)
        except Exception as e:
            print("Error al generar PDF:", e)
        self.cart_list.clear()
        self.refresh_products()

    def generate_invoice_pdf(self, sale_id):
        v, items = self.db.get_sale(sale_id)
        if REPORTLAB_AVAILABLE:
            path = QFileDialog.getSaveFileName(self, "Guardar factura PDF", f"factura_{v['factura']}.pdf", "PDF Files (*.pdf)")[0]
            if not path:
                return
            c = canvas.Canvas(path, pagesize=letter)
            c.setFont("Helvetica-Bold", 14)
            c.drawString(50,750,"Factura")
            c.setFont("Helvetica", 10)
            c.drawString(50,730,f"Factura: {v['factura']}")
            c.drawString(50,715,f"Fecha: {v['created_at']}")
            y = 680
            c.drawString(50,y,"Items:")
            y -= 20
            for it in items:
                line = f"{it['nombre']} x{it['cantidad']} @ {it['precio_unitario']:.2f} = {it['subtotal']:.2f}"
                c.drawString(60,y,line)
                y -= 16
            y -= 10
            c.drawString(50,y,f"Subtotal: {v['total'] - v['impuestos'] + v['descuento']:.2f}")
            y -= 16
            c.drawString(50,y,f"Impuestos: {v['impuestos']:.2f}")
            y -= 16
            c.drawString(50,y,f"Descuento: {v['descuento']:.2f}")
            y -= 16
            c.drawString(50,y,f"Total: {v['total']:.2f}")
            c.showPage()
            c.save()
            QMessageBox.information(self, "PDF", f"Factura guardada: {path}")
        else:
            # fallback: guardar TXT
            path = QFileDialog.getSaveFileName(self, "Guardar recibo TXT", f"factura_{v['factura']}.txt", "Text Files (*.txt)")[0]
            if not path:
                return
            with open(path, "w", encoding="utf-8") as f:
                f.write(f"Factura: {v['factura']}\nFecha: {v['created_at']}\n\nItems:\n")
                for it in items:
                    f.write(f"- {it['nombre']} x{it['cantidad']} @ {it['precio_unitario']:.2f} = {it['subtotal']:.2f}\n")
                f.write(f"\nTotal: {v['total']:.2f}\n")
            QMessageBox.information(self, "TXT", f"Recibo guardado: {path}")

    def tab_reports(self):
        w = QWidget()
        layout = QVBoxLayout()
        btn_export_csv = QPushButton("Exportar ventas CSV")
        btn_export_csv.clicked.connect(self.export_sales_csv)
        layout.addWidget(btn_export_csv)
        btn_export_xlsx = QPushButton("Exportar ventas XLSX")
        btn_export_xlsx.clicked.connect(self.export_sales_xlsx)
        layout.addWidget(btn_export_xlsx)
        w.setLayout(layout)
        return w

    def export_sales_csv(self):
        path = QFileDialog.getSaveFileName(self, "Export CSV", "ventas.csv", "CSV Files (*.csv)")[0]
        if not path: return
        c = self.db.conn.cursor()
        c.execute("SELECT * FROM ventas ORDER BY created_at")
        rows = c.fetchall()
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(rows[0].keys() if rows else ["id","factura","cliente_id","vendedor_id","total","impuestos","descuento","created_at"])
            for r in rows:
                w.writerow([r[k] for k in r.keys()])
        QMessageBox.information(self, "Export", f"Ventas exportadas: {path}")

    def export_sales_xlsx(self):
        if not OPENPYXL_AVAILABLE:
            QMessageBox.warning(self, "XLSX", "openpyxl no instalado. Instalar para XLSX.")
            return self.export_sales_csv()
        path = QFileDialog.getSaveFileName(self, "Export XLSX", "ventas.xlsx", "Excel Files (*.xlsx)")[0]
        if not path: return
        wb = openpyxl.Workbook()
        ws = wb.active
        c = self.db.conn.cursor()
        c.execute("SELECT * FROM ventas ORDER BY created_at")
        rows = c.fetchall()
        if not rows:
            ws.append(["Sin ventas"])
        else:
            ws.append(list(rows[0].keys()))
            for r in rows:
                ws.append([r[k] for k in r.keys()])
        wb.save(path)
        QMessageBox.information(self, "Export", f"Ventas exportadas: {path}")

    def tab_config(self):
        w = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(QLabel(f"Usuario: {self.user['username']}  Rol: {self.user['role']}"))
        btn_add_user = QPushButton("Crear usuario (admin solo)")
        btn_add_user.clicked.connect(self.create_user)
        layout.addWidget(btn_add_user)
        btn_backup = QPushButton("Backup DB")
        btn_backup.clicked.connect(self.backup_db)
        layout.addWidget(btn_backup)
        w.setLayout(layout)
        return w

    def create_user(self):
        if self.user['role'] != 'admin':
            QMessageBox.warning(self, "Permiso", "Solo admin puede crear usuarios")
            return
        u, ok = QtWidgets.QInputDialog.getText(self, "Usuario", "Username")
        if not ok or not u.strip(): return
        p, ok2 = QtWidgets.QInputDialog.getText(self, "Password", "Password")
        if not ok2 or not p.strip(): return
        role, ok3 = QtWidgets.QInputDialog.getItem(self, "Rol", "Rol:", ["vendedor","admin"], 0, False)
        if not ok3: return
        self.db.add_user(u.strip(), p.strip(), role)
        QMessageBox.information(self, "OK", "Usuario creado")

    def backup_db(self):
        path = QFileDialog.getSaveFileName(self, "Guardar backup", f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db", "DB Files (*.db)")[0]
        if not path: return
        self.db.conn.commit()
        self.db.conn.close()
        import shutil
        shutil.copyfile(self.db.fn, path)
        # re-open
        self.db.conn = sqlite3.connect(self.db.fn, check_same_thread=False)
        self.db.conn.row_factory = sqlite3.Row
        QMessageBox.information(self, "Backup", f"Backup guardado: {path}")

def main():
    app = QApplication(sys.argv)
    db = DB()
    dlg = LoginDialog(db)
    if dlg.exec_() != QtWidgets.QDialog.Accepted:
        sys.exit(0)
    user = dlg.auth_user
    mw = MainWindow(db, user)
    mw.show()
    sys.exit(app.exec_())

if __name__=="__main__":
    main()
