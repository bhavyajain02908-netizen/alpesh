import sqlite3

db_path = 'app/office_brain.db'
conn = sqlite3.connect(db_path)
c = conn.cursor()

c.execute('''
    CREATE TABLE IF NOT EXISTS global_settings (
        setting_key TEXT PRIMARY KEY,
        setting_value TEXT
    )
''')

# Insert default busy settings
c.execute("INSERT OR IGNORE INTO global_settings (setting_key, setting_value) VALUES ('busy_enabled', '0')")
c.execute("INSERT OR IGNORE INTO global_settings (setting_key, setting_value) VALUES ('busy_db_path', '\\\\192.168.29.147\\BusyData\\Comp0001\\Data.bda')")
c.execute("INSERT OR IGNORE INTO global_settings (setting_key, setting_value) VALUES ('busy_db_password', '')")

conn.commit()
conn.close()
print("global_settings table created successfully.")
