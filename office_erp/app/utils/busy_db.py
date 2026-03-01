try:
    import pypyodbc
except ImportError:
    pypyodbc = None
import sqlite3
from datetime import datetime

class BusyDB:
    def __init__(self, db_path='app/office_brain.db'):
        self.lite_db_path = db_path
        self._load_config()

    def _load_config(self):
        try:
            conn = sqlite3.connect(self.lite_db_path)
            c = conn.cursor()
            c.execute("SELECT setting_key, setting_value FROM global_settings WHERE setting_key IN ('busy_enabled', 'busy_db_path', 'busy_db_password')")
            settings = {r[0]: r[1] for r in c.fetchall()}
            conn.close()

            self.enabled = settings.get('busy_enabled') == '1' and pypyodbc is not None
            self.path = settings.get('busy_db_path', '')
            self.password = settings.get('busy_db_password', '')
        except Exception:
            self.enabled = False
            self.path = ''
            self.password = ''

    def get_connection(self):
        if not self.enabled or not self.path:
            return None
        conn_str = f'Driver={{Microsoft Access Driver (*.mdb, *.accdb)}};DBQ={self.path};PWD={self.password};'
        try:
            return pypyodbc.connect(conn_str)
        except Exception:
            return None

    def get_dashboard_metrics(self, date_str=None):
        if not self.enabled:
            return None

        if not date_str:
            date_str = datetime.today().strftime('%Y-%m-%d')
            
        metrics = {
            'todays_sales': 0,
            'todays_receipts': 0
        }

        conn = self.get_connection()
        if not conn:
            return metrics

        try:
            cursor = conn.cursor()
            
            # 1. Today's Sales (vchtype = 9)
            cursor.execute("SELECT SUM(vchamtbasecur) FROM Tran1 WHERE vchtype = 9 AND date = ?", (f"{date_str} 00:00:00",))
            row = cursor.fetchone()
            if row and row[0]:
                metrics['todays_sales'] = round(row[0], 2)

            # 2. Today's Receipts (vchtype = 14)
            cursor.execute("SELECT SUM(vchamtbasecur) FROM Tran1 WHERE vchtype = 14 AND date = ?", (f"{date_str} 00:00:00",))
            row_receipt = cursor.fetchone()
            if row_receipt and row_receipt[0]:
                metrics['todays_receipts'] = round(row_receipt[0], 2)

        except Exception as e:
            print("Busy DB Error:", e)
        finally:
            conn.close()
            
        return metrics

    def get_outstandings(self):
        if not self.enabled:
            return []
            
        conn = self.get_connection()
        if not conn:
            return []
            
        try:
            cursor = conn.cursor()
            
            # Query to get Ledger Breakdown
            # m.d1 = Opening Balance Amount
            # m.b1 = True if Credit, False if Debit
            # t.value1 = Tran2 double entry value (negative = Debit from Party)
            q = """
                SELECT 
                    m.name AS party_name,
                    m.d1 AS op_bal_amt,
                    m.b1 AS op_bal_is_cr,
                    SUM(IIF(t.vchtype = 9, -t.value1, 0)) AS total_sales,
                    SUM(IIF(t.vchtype = 14, t.value1, 0)) AS total_receipts,
                    SUM(-t.value1) AS net_transactions
                FROM Tran2 t
                INNER JOIN Master1 m ON t.mastercode1 = m.code
                WHERE m.mastertype = 2
                GROUP BY m.name, m.d1, m.b1
            """
            cursor.execute(q)
            rows = cursor.fetchall()
            
            outstandings = []
            for r in rows:
                party_name = r[0]
                op_bal_amt = r[1] or 0
                op_bal_is_cr = r[2]
                sales = r[3] or 0
                receipts = r[4] or 0
                net_tx = r[5] or 0
                
                # Debit = Positive (Owed to Us)
                # Credit = Negative (Owed by Us)
                op_bal = -op_bal_amt if op_bal_is_cr else op_bal_amt
                
                due_amount = op_bal + net_tx
                
                if due_amount > 1: # Only show parties who owe us money
                    outstandings.append({
                        'party_name': party_name,
                        'opening_balance': round(op_bal, 2),
                        'total_sales': round(sales, 2),
                        'total_receipts': round(receipts, 2),
                        'due_amount': round(due_amount, 2)
                    })
            
            # Sort by Due Amount descending
            outstandings.sort(key=lambda x: x['due_amount'], reverse=True)
            return outstandings
            
        except Exception as e:
            print("Busy Outstandings Error:", e)
            return []
        finally:
            if conn:
                conn.close()

    def get_analytics(self, start_date, end_date):
        if not self.enabled:
            return None
            
        metrics = {
            'total_sales': 0,
            'total_purchases': 0,
            'total_receipts': 0,
            'total_payments': 0,
            'transactions': []
        }
        
        conn = self.get_connection()
        if not conn:
            return metrics
            
        try:
            cursor = conn.cursor()
            
            # Format dates for MS Access
            sd = f"{start_date} 00:00:00"
            ed = f"{end_date} 23:59:59"
            
            # Aggregate queries
            queries = {
                'total_sales': "SELECT SUM(vchamtbasecur) FROM Tran1 WHERE vchtype = 9 AND date >= ? AND date <= ?",
                'total_purchases': "SELECT SUM(vchamtbasecur) FROM Tran1 WHERE vchtype IN (2, 3) AND date >= ? AND date <= ?",
                'total_receipts': "SELECT SUM(vchamtbasecur) FROM Tran1 WHERE vchtype = 14 AND date >= ? AND date <= ?",
                'total_payments': "SELECT SUM(vchamtbasecur) FROM Tran1 WHERE vchtype = 11 AND date >= ? AND date <= ?"
            }
            
            for key, q in queries.items():
                cursor.execute(q, (sd, ed))
                row = cursor.fetchone()
                if row and row[0]:
                    metrics[key] = round(row[0], 2)
                    
            # Details: Top 50 mixed recent transactions
            # Type mapping: 9=Sale, 2/3=Purc, 14=Rect, 11=Pymt
            q_details = """
                SELECT TOP 100 date, vchno, vchtype, vchamtbasecur
                FROM Tran1 
                WHERE vchtype IN (2, 3, 9, 11, 14) AND date >= ? AND date <= ?
                ORDER BY date DESC
            """
            cursor.execute(q_details, (sd, ed))
            rows = cursor.fetchall()
            
            type_map = {9: 'Sale', 2: 'Purchase', 3: 'Purchase', 14: 'Receipt', 11: 'Payment'}
            
            for r in rows:
                dt_obj = r[0]
                m_type = type_map.get(r[2], 'Unknown')
                metrics['transactions'].append({
                    'date': dt_obj.strftime('%d-%b-%Y') if dt_obj else '',
                    'vchno': r[1].strip() if r[1] else '',
                    'vchtype': m_type,
                    'amount': round(r[3], 2) if r[3] else 0
                })

        except Exception as e:
            print("Busy Analytics Error:", e)
        finally:
            conn.close()
            
        return metrics
