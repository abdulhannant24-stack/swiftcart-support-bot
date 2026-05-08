import psycopg2
from app.config import DATABASE_URL

print("=" * 50)
print("TEST 1: Connect to Supabase PostgreSQL")

try:
    conn   = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("SELECT version();")
    version = cursor.fetchone()
    print(f"  Connected! PostgreSQL version:")
    print(f"  {version[0][:60]}...")
    conn.close()
    print("✅ PASSED\n")
except Exception as e:
    print(f"❌ FAILED — {str(e)}")
    raise

print("TEST 2: Confirm we can create and drop a test table")
try:
    conn   = psycopg2.connect(DATABASE_URL)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE IF NOT EXISTS _connection_test (id SERIAL PRIMARY KEY);")
    cursor.execute("DROP TABLE _connection_test;")
    conn.commit()
    conn.close()
    print("✅ PASSED\n")
except Exception as e:
    print(f"❌ FAILED — {str(e)}")
    raise

print("=" * 50)
print("🎉 Supabase connection verified!")