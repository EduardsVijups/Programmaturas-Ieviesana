#!/usr/bin/env python3
"""
Database Migration Script for Fuel Prices Project

This script manages database schema migrations using a versioned approach.
Each migration is a function that takes a database connection and applies changes.
"""

import sqlite3
from pathlib import Path
from typing import Callable, List, Tuple, Optional

# Migration type: (version_number, description, migration_function)
Migration = Tuple[int, str, Callable[[sqlite3.Connection], None]]


def get_db_path() -> Path:
    """Get the database file path."""
    return Path(__file__).parent / "fuel_prices.db"


def get_connection() -> sqlite3.Connection:
    """Get a database connection with row factory."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def init_migration_table(conn: sqlite3.Connection) -> None:
    """Create the schema_migrations table if it doesn't exist."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    conn.commit()


def get_applied_migrations(conn: sqlite3.Connection) -> List[int]:
    """Get list of already applied migration versions."""
    cursor = conn.execute("SELECT version FROM schema_migrations ORDER BY version")
    return [row[0] for row in cursor.fetchall()]


def apply_migration(conn: sqlite3.Connection, version: int, description: str) -> None:
    """Record a migration as applied."""
    conn.execute(
        "INSERT INTO schema_migrations (version, description) VALUES (?, ?)",
        (version, description)
    )
    conn.commit()


# ============================================================
# MIGRATION DEFINITIONS
# ============================================================

def migration_001_initial_schema(conn: sqlite3.Connection) -> None:
    """Migration 1: Create initial fuel_prices table."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fuel_prices (
            id INTEGER PRIMARY KEY,
            station TEXT NOT NULL,
            price REAL NOT NULL,
            price_date TEXT NOT NULL
        )
    """)
    # Add index for common queries
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_date
        ON fuel_prices(price_date)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_station
        ON fuel_prices(station)
    """)


def migration_002_add_unique_constraint(conn: sqlite3.Connection) -> None:
    """Migration 2: Add unique constraint to prevent duplicate entries.

    This prevents saving the same station/date combination twice.
    Note: This will fail if duplicates already exist in the database.
    Run migration_003_clean_duplicates first if needed.
    """
    # SQLite doesn't support adding UNIQUE constraint to existing table directly.
    # We need to recreate the table.
    conn.execute("""
        CREATE TABLE fuel_prices_new (
            id INTEGER PRIMARY KEY,
            station TEXT NOT NULL,
            price REAL NOT NULL,
            price_date TEXT NOT NULL,
            UNIQUE(station, price_date)
        )
    """)

    conn.execute("""
        INSERT INTO fuel_prices_new (id, station, price, price_date)
        SELECT id, station, price, price_date FROM fuel_prices
    """)

    conn.execute("DROP TABLE fuel_prices")
    conn.execute("ALTER TABLE fuel_prices_new RENAME TO fuel_prices")

    # Recreate indexes
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_date
        ON fuel_prices(price_date)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_station
        ON fuel_prices(station)
    """)


def migration_003_clean_duplicates(conn: sqlite3.Connection) -> None:
    """Migration 3: Remove duplicate entries keeping the latest (highest id)."""
    conn.execute("""
        DELETE FROM fuel_prices
        WHERE id NOT IN (
            SELECT MAX(id)
            FROM fuel_prices
            GROUP BY station, price_date
        )
    """)


def migration_004_add_fuel_type(conn: sqlite3.Connection) -> None:
    """Migration 4: Add fuel_type column to support multiple fuel types."""
    conn.execute("ALTER TABLE fuel_prices ADD COLUMN fuel_type TEXT DEFAULT 'e95'")

    # Update existing records
    conn.execute("UPDATE fuel_prices SET fuel_type = 'e95' WHERE fuel_type IS NULL")

    # Make it NOT NULL after populating
    conn.execute("""
        CREATE TABLE fuel_prices_new (
            id INTEGER PRIMARY KEY,
            station TEXT NOT NULL,
            price REAL NOT NULL,
            price_date TEXT NOT NULL,
            fuel_type TEXT NOT NULL DEFAULT 'e95',
            UNIQUE(station, price_date, fuel_type)
        )
    """)

    conn.execute("""
        INSERT INTO fuel_prices_new (id, station, price, price_date, fuel_type)
        SELECT id, station, price, price_date, fuel_type FROM fuel_prices
    """)

    conn.execute("DROP TABLE fuel_prices")
    conn.execute("ALTER TABLE fuel_prices_new RENAME TO fuel_prices")

    # Recreate indexes
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_date
        ON fuel_prices(price_date)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_station
        ON fuel_prices(station)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_fuel_type
        ON fuel_prices(fuel_type)
    """)


def migration_005_rename_price_to_fuel_price(conn: sqlite3.Connection) -> None:
    """Migration 5: Rename 'price' column to 'fuel_price'."""
    # SQLite doesn't support RENAME COLUMN directly, so recreate table
    conn.execute("""
        CREATE TABLE fuel_prices_new (
            id INTEGER PRIMARY KEY,
            station TEXT NOT NULL,
            fuel_price REAL NOT NULL,
            price_date TEXT NOT NULL,
            fuel_type TEXT NOT NULL DEFAULT 'e95',
            UNIQUE(station, price_date, fuel_type)
        )
    """)

    conn.execute("""
        INSERT INTO fuel_prices_new (id, station, fuel_price, price_date, fuel_type)
        SELECT id, station, price, price_date, fuel_type FROM fuel_prices
    """)

    conn.execute("DROP TABLE fuel_prices")
    conn.execute("ALTER TABLE fuel_prices_new RENAME TO fuel_prices")

    # Recreate indexes
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_date
        ON fuel_prices(price_date)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_station
        ON fuel_prices(station)
    """)
    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_fuel_prices_fuel_type
        ON fuel_prices(fuel_type)
    """)


# List of all migrations in order
MIGRATIONS: List[Migration] = [
    (1, "Create initial fuel_prices table with indexes", migration_001_initial_schema),
    (2, "Add unique constraint on (station, price_date)", migration_002_add_unique_constraint),
    (3, "Clean duplicate entries", migration_003_clean_duplicates),
    (4, "Add fuel_type column for multi-fuel support", migration_004_add_fuel_type),
    (5, "Rename 'price' column to 'fuel_price'", migration_005_rename_price_to_fuel_price),
]


# ============================================================
# MIGRATION RUNNER
# ============================================================

def run_migrations(target_version: Optional[int] = None) -> None:
    """Run all pending migrations up to target_version (or latest if None)."""
    conn = get_connection()
    try:
        init_migration_table(conn)
        applied = get_applied_migrations(conn)

        print(f"Current schema version: {max(applied) if applied else 0}")
        print(f"Target version: {target_version or max(m[0] for m in MIGRATIONS)}")
        print("-" * 50)

        for version, description, migration_func in MIGRATIONS:
            if target_version and version > target_version:
                break

            if version in applied:
                print(f"  [SKIP] v{version}: {description} (already applied)")
                continue

            print(f"  [RUN]  v{version}: {description}")
            try:
                migration_func(conn)
                apply_migration(conn, version, description)
                print(f"  [OK]   v{version}: Applied successfully")
            except Exception as e:
                print(f"  [FAIL] v{version}: {e}")
                conn.rollback()
                raise

        print("-" * 50)
        final_version = max(get_applied_migrations(conn))
        print(f"Migration complete. Current version: {final_version}")

    finally:
        conn.close()


def show_status() -> None:
    """Show migration status without running anything."""
    conn = get_connection()
    try:
        init_migration_table(conn)
        applied = get_applied_migrations(conn)

        print("Migration Status:")
        print("=" * 60)
        print(f"{'Version':<10} {'Status':<10} {'Description'}")
        print("-" * 60)

        for version, description, _ in MIGRATIONS:
            status = "APPLIED" if version in applied else "PENDING"
            print(f"{version:<10} {status:<10} {description}")

        print("-" * 60)
        print(f"Applied: {len(applied)}/{len(MIGRATIONS)}")

    finally:
        conn.close()


def rollback_migration(_version: int) -> None:
    """Rollback a specific migration (not implemented - migrations should be forward-only)."""
    print("Rollback not supported. Migrations are forward-only.")
    print("To undo changes, restore from backup or write a new migration.")


def create_migration_template(description: str) -> None:
    """Create a new migration template file."""
    next_version = max(m[0] for m in MIGRATIONS) + 1

    template = f'''def migration_{next_version:03d}_{description.lower().replace(" ", "_")}(conn: sqlite3.Connection) -> None:
    """Migration {next_version}: {description}."""
    # TODO: Implement migration logic
    pass
'''
    print(f"Next migration version: {next_version}")
    print(f"Add this function to migrate.py:")
    print(template)


# ============================================================
# CLI ENTRY POINT
# ============================================================

def main():
    import argparse

    parser = argparse.ArgumentParser(description="Database migration tool")
    subparsers = parser.add_subparsers(dest="command", help="Commands")

    # migrate command
    migrate_parser = subparsers.add_parser("migrate", help="Run pending migrations")
    migrate_parser.add_argument("--to", type=int, help="Migrate to specific version")

    # status command
    subparsers.add_parser("status", help="Show migration status")

    # create command
    create_parser = subparsers.add_parser("create", help="Create migration template")
    create_parser.add_argument("description", help="Migration description")

    args = parser.parse_args()

    if args.command == "migrate":
        run_migrations(args.to)
    elif args.command == "status":
        show_status()
    elif args.command == "create":
        create_migration_template(args.description)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()