try:
    from .EXTRACT.Scraper import run_scraping
    from .TRANSFORM.Cleaning import clean_record
    from .load.to_sql import insert_many_records
except ImportError:
    from EXTRACT.Scraper import run_scraping
    from TRANSFORM.Cleaning import clean_record
    from load.to_sql import insert_many_records


def main():
    records = run_scraping()
    cleaned_records = [clean_record(record) for record in records]
    insert_many_records(cleaned_records)


if __name__ == "__main__":
    main()
