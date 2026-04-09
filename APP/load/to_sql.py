import os

import pyodbc
from dotenv import load_dotenv

load_dotenv()


def get_db_connection():
    driver = os.getenv("DB_DRIVER")
    server = os.getenv("DB_SERVER")
    database = os.getenv("DB_DATABASE")
    uid = os.getenv("DB_UID")
    pwd = os.getenv("DB_PWD")

    conn_str = (
        f"DRIVER={{{driver}}};"
        f"SERVER={server};"
        f"DATABASE={database};"
        f"UID={uid};"
        f"PWD={pwd};"
        f"TrustServerCertificate=yes;"
    )

    return pyodbc.connect(conn_str)


def record_exists(conn, record: dict) -> bool:
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT 1
        FROM raw_manifestos
        WHERE manifest_id = ?
          AND ISNULL(numero_encomenda, '') = ISNULL(?, '')
          AND ISNULL(sale_order, '') = ISNULL(?, '')
          AND ISNULL(data_manifesto, '') = ISNULL(?, '')
        """,
        record.get("manifest_id"),
        record.get("numero_encomenda"),
        record.get("sale_order"),
        record.get("data_manifesto"),
    )
    return cursor.fetchone() is not None


def insert_manifest_record(conn, record: dict):
    manifest_id = record.get("manifest_id")

    if manifest_id is None:
        print("Registro ignorado: manifest_id ausente.")
        return False

    if record_exists(conn, record):
        print(
            "Registro ignorado: ja existe para "
            f"manifest_id={manifest_id}, numero_encomenda={record.get('numero_encomenda')}."
        )
        return False

    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO raw_manifestos (
            manifest_id,
            numero_encomenda,
            sale_order,
            data_manifesto,
            servico,
            volume,
            pais,
            embalador,
            tempo_execucao
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        manifest_id,
        record.get("numero_encomenda"),
        record.get("sale_order"),
        record.get("data_manifesto"),
        record.get("servico"),
        record.get("volume"),
        record.get("pais"),
        record.get("embalador"),
        record.get("tempo_execucao"),
    )
    return True


def insert_many_records(records: list[dict]):
    if not records:
        print("Nenhum registro para inserir.")
        return

    conn = get_db_connection()
    inserted = 0

    try:
        for record in records:
            if insert_manifest_record(conn, record):
                inserted += 1

        conn.commit()
        print(f"{inserted} registros inseridos com sucesso.")
    finally:
        conn.close()
