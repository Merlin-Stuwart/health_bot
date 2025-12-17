import mysql.connector
from config import MYSQL_HOST, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DB

conn = mysql.connector.connect(
    host=MYSQL_HOST,
    user=MYSQL_USER,
    password=MYSQL_PASSWORD,
    database=MYSQL_DB
)

cur = conn.cursor(dictionary=True)

cur.execute("""
CREATE TABLE IF NOT EXISTS user_profile (
  user_id BIGINT PRIMARY KEY,
  height INT,
  weight FLOAT,
  age INT,
  gender VARCHAR(10),
  goal_weight FLOAT,
  target_calories INT,
  protein INT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS daily_meals (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT,
  date DATE,
  calories INT,
  protein INT,
  carbs INT,
  fat INT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS weight_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT,
  date DATE,
  weight FLOAT
)
""")

conn.commit()
