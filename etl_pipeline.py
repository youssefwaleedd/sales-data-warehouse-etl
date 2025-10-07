import pandas as pd
import os
import sys
from sqlalchemy import create_engine
import logging
import shutil

# Get the directory where the script is running
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# --- 1. Centralized Configuration ---
CONFIG = {
    "RAW_DATA_DIR": os.path.join(SCRIPT_DIR, "raw_data"),
    "DATABASE_FILE_PATH": os.path.join(SCRIPT_DIR, "phone_warehouse.db"),
    "WAREHOUSE_TABLE_NAME": "Fact_Phone_Specifications",
    "SOURCES": {
        "2012": "phones 2012.csv",
        "2013": "phones 2013.csv"
    },
    "REQUIRED_COLUMNS": ["Model", "CPU", "Storage Capacity", "RAM", "OS", "UI", "Dimensions", "Weight"],
    "LOG_FILE": os.path.join(SCRIPT_DIR, "etl_log.txt"),
    "REPORT_DIR": os.path.join(SCRIPT_DIR, "reports"),
    "REPORT_FILE": "phone_specifications_report.csv"
}

# Set up logging
logging.basicConfig(
    filename=CONFIG["LOG_FILE"],
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

def extract(config):
    """E: Extracts data from the raw CSV files."""
    logging.info("--- EXTRACT: Starting data extraction ---")
    dataframes = {}

    if not os.path.isdir(config["RAW_DATA_DIR"]):
        msg = f"❌ ERROR: The required data folder was not found: {config['RAW_DATA_DIR']}"
        logging.error(msg)
        sys.exit(1)

    for year, filename in config["SOURCES"].items():
        file_path = os.path.join(config["RAW_DATA_DIR"], filename)
        try:
            df = pd.read_csv(file_path)
            df["Year"] = int(year)
            dataframes[year] = df
            logging.info(f"✅ Extracted data for {year} ({len(df)} records) from {filename}")
        except FileNotFoundError:
            msg = f"❌ ERROR: Source file not found: {file_path}"
            logging.error(msg)
            raise
        except Exception as e:
            msg = f"❌ ERROR: Failed to read file {file_path}. Error: {e}"
            logging.error(msg)
            raise

    return dataframes.values()

def transform(dataframes, config):
    """T: Cleans, validates, and integrates the data."""
    logging.info("--- TRANSFORM: Starting data transformation ---")
    integrated_df = pd.concat(dataframes, ignore_index=True)

    ram_null_count = integrated_df["RAM"].isnull().sum()
    if ram_null_count > 0:
        logging.warning(f"⚠️ WARNING: Found {ram_null_count} rows with missing RAM values. Dropping these.")
        integrated_df.dropna(subset=["RAM"], inplace=True)

    for col in ["Model", "CPU", "OS"]:
        integrated_df[col] = integrated_df[col].astype(str).str.strip()

    logging.info(f"✅ Data transformation complete. Total records: {len(integrated_df)}")
    return integrated_df

def load(dataframe, config):
    """L: Loads the integrated data into the SQLite Database and generates report."""
    logging.info("--- LOAD: Starting database load ---")
    db_path = config["DATABASE_FILE_PATH"]
    table_name = config["WAREHOUSE_TABLE_NAME"]
    report_path = os.path.join(config["REPORT_DIR"], config["REPORT_FILE"])

    # Backup existing database
    if os.path.exists(db_path):
        backup_path = db_path + ".backup"
        shutil.copy(db_path, backup_path)
        logging.info(f"✅ Backed up database to {backup_path}")

    # Create engine
    try:
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        engine = create_engine(f"sqlite:///{db_path}")
        logging.info(f"🔗 Connected to database: {os.path.basename(db_path)}")
    except Exception as e:
        msg = f"❌ ERROR: Could not create database engine. {e}"
        logging.error(msg)
        raise

    # Load to SQL
    try:
        dataframe.to_sql(name=table_name, con=engine, if_exists="replace", index=False)
        logging.info(f"✅ Data loaded successfully into table: {table_name}")
    except Exception as e:
        msg = f"❌ ERROR: Failed to load data to SQL table. {e}"
        logging.error(msg)
        raise
    finally:
        engine.dispose()

    # Generate CSV report for publishing
    os.makedirs(config["REPORT_DIR"], exist_ok=True)
    dataframe.to_csv(report_path, index=False)
    logging.info(f"✅ Report generated and published: {report_path}")

def main():
    """Executes the complete ETL pipeline."""
    try:
        extracted_data = extract(CONFIG)
        fact_table = transform(extracted_data, CONFIG)
        load(fact_table, CONFIG)
        logging.info("--- ETL PIPELINE COMPLETED SUCCESSFULLY ---")
    except Exception as e:
        logging.error(f"--- ETL PIPELINE FAILED DUE TO AN ERROR: {e} ---")
        sys.exit(1)

if __name__ == "__main__":
    main()