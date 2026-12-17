import psycopg2


class LeadDatabase:
    def __init__(self, database_url):
        self.connection = psycopg2.connect(database_url)
        self.ensure_tables_exist()

    def ensure_tables_exist(self):
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS seen_leads (
                    lead_id TEXT PRIMARY KEY,
                    created_time TIMESTAMPTZ,
                    full_name TEXT,
                    email TEXT,
                    phone TEXT,
                    fetched_at TIMESTAMPTZ DEFAULT NOW()
                )
                """
            )
        self.connection.commit()

    def is_lead_seen(self, lead_id):
        with self.connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM seen_leads WHERE lead_id = %s",
                (lead_id,),
            )
            return cursor.fetchone() is not None

    def mark_lead_seen(self, lead):
        with self.connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO seen_leads (lead_id, created_time, full_name, email, phone)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (lead_id) DO NOTHING
                """,
                (
                    lead.get("lead_id"),
                    lead.get("created_time"),
                    lead.get("full_name"),
                    lead.get("email"),
                    lead.get("phone"),
                ),
            )
        self.connection.commit()

    def get_seen_lead_count(self):
        with self.connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) FROM seen_leads")
            return cursor.fetchone()[0]

    def close(self):
        self.connection.close()
