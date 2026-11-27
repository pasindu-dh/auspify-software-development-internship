"""Seed the Inventory Management System with realistic demo data.

Usage (from the project root, with the virtual environment active):

    python seed_demo.py            # add missing demo records
    python seed_demo.py --reset    # clear all data, then reseed

The application itself always starts with an empty database; demo data is only
created when this script is run explicitly.  Every stock movement is written
through the same atomic database functions used by the application, so the
opening balances, receipts, issues and adjustments always reconcile.
"""

from __future__ import annotations

import argparse
import random
from datetime import date, timedelta
from decimal import Decimal

import database
from app import create_app

RANDOM_SEED = 20261127

CATEGORIES = [
    ("Electronics", "Computing, audio and display equipment."),
    ("Office Supplies", "Consumables and everyday office stationery."),
    ("Furniture", "Desks, chairs and storage for the workplace."),
    ("Networking", "Cables, switches, routers and network accessories."),
    ("Accessories", "Bags, stands, sleeves and supporting accessories."),
    ("Storage", "SSDs, NAS drives and removable storage media."),
]

SUPPLIERS = [
    ("TechWorld Lanka", "orders@techworld.lk", "+94 11 234 5601", "12 Galle Road, Colombo 03"),
    ("Digital Hub", "sales@digitalhub.lk", "+94 11 234 5602", "48 Union Place, Colombo 02"),
    ("SoundLine", "hello@soundline.lk", "+94 11 234 5603", "7 Havelock Road, Colombo 05"),
    ("PaperWorld", "orders@paperworld.lk", "+94 11 234 5604", "90 High Level Road, Nugegoda"),
    ("FurniMart", "sales@furnimart.lk", "+94 11 234 5605", "221 Kandy Road, Kelaniya"),
    ("NetPro", "procurement@netpro.lk", "+94 11 234 5606", "15 Nawala Road, Rajagiriya"),
    ("DataStore", "orders@datastore.lk", "+94 11 234 5607", "33 Duplication Road, Colombo 04"),
]

# name, sku, category, supplier, purchase price, selling price, minimum, status
PRODUCTS = [
    ("Wireless Keyboard", "ELE-KB-001", "Electronics", "TechWorld Lanka", "3500.00", "5250.00", 10, "healthy",
     "Slim 2.4 GHz wireless keyboard with quiet keys."),
    ("Mechanical Keyboard", "ELE-KB-002", "Electronics", "TechWorld Lanka", "7500.00", "11000.00", 6, "low",
     "Hot-swappable mechanical keyboard with RGB backlight."),
    ("Wireless Mouse", "ELE-MS-001", "Electronics", "TechWorld Lanka", "1800.00", "2900.00", 15, "healthy",
     "Ergonomic wireless mouse with adjustable DPI."),
    ("USB-C Hub", "ELE-HB-001", "Electronics", "TechWorld Lanka", "4200.00", "6500.00", 8, "healthy",
     "Seven-in-one USB-C hub with HDMI and card reader."),
    ("27-inch Monitor", "ELE-MN-001", "Electronics", "Digital Hub", "42000.00", "58000.00", 4, "low",
     "27-inch QHD IPS monitor with height adjustment."),
    ("Laptop Stand", "ACC-LS-001", "Accessories", "Digital Hub", "2800.00", "4500.00", 10, "healthy",
     "Adjustable aluminium laptop stand."),
    ("Laptop Sleeve", "ACC-SL-001", "Accessories", "Digital Hub", "1500.00", "2500.00", 12, "out",
     "Padded 14-inch laptop sleeve with accessory pocket."),
    ("Webcam 1080p", "ELE-WC-001", "Electronics", "Digital Hub", "6500.00", "9500.00", 5, "healthy",
     "Full HD webcam with dual microphones."),
    ("Bluetooth Speaker", "ELE-SP-001", "Electronics", "SoundLine", "5200.00", "7800.00", 6, "healthy",
     "Portable Bluetooth speaker with 12-hour battery."),
    ("Noise-Cancelling Headphones", "ELE-HP-001", "Electronics", "SoundLine", "18500.00", "26500.00", 4, "low",
     "Over-ear wireless headphones with active noise cancellation."),
    ("A4 Copy Paper (500 sheets)", "OFF-PR-001", "Office Supplies", "PaperWorld", "950.00", "1350.00", 50, "healthy",
     "80 gsm A4 copier paper, one ream."),
    ("Ballpoint Pens (Box of 50)", "OFF-PN-001", "Office Supplies", "PaperWorld", "750.00", "1150.00", 30, "healthy",
     "Blue ballpoint pens in a box of fifty."),
    ("Document File Box", "OFF-FB-001", "Office Supplies", "PaperWorld", "420.00", "680.00", 25, "low",
     "A4 document file box with lid."),
    ("Stapler", "OFF-ST-001", "Office Supplies", "PaperWorld", "650.00", "1050.00", 15, "healthy",
     "Heavy-duty desk stapler with staple remover."),
    ("Whiteboard Marker Set", "OFF-WM-001", "Office Supplies", "PaperWorld", "380.00", "620.00", 20, "out",
     "Four-colour dry-wipe marker set."),
    ("Sticky Notes Pack", "OFF-SN-001", "Office Supplies", "PaperWorld", "320.00", "520.00", 40, "healthy",
     "Assorted sticky notes, five pads per pack."),
    ("Ergonomic Office Chair", "FUR-CH-001", "Furniture", "FurniMart", "24500.00", "34500.00", 3, "healthy",
     "Mesh-back ergonomic chair with lumbar support."),
    ("Height-Adjustable Desk", "FUR-DK-001", "Furniture", "FurniMart", "58000.00", "76000.00", 2, "low",
     "Electric sit-stand desk with memory presets."),
    ("Steel Filing Cabinet", "FUR-FC-001", "Furniture", "FurniMart", "19500.00", "27500.00", 2, "healthy",
     "Three-drawer lockable steel filing cabinet."),
    ("Desk Organiser", "FUR-OR-001", "Furniture", "FurniMart", "1450.00", "2300.00", 10, "healthy",
     "Wooden desktop organiser with six compartments."),
    ("Cat6 Network Cable (5m)", "NET-CB-001", "Networking", "NetPro", "850.00", "1350.00", 25, "healthy",
     "Cat6 Ethernet patch cable, five metres."),
    ("8-Port Gigabit Switch", "NET-SW-001", "Networking", "NetPro", "12500.00", "17800.00", 4, "healthy",
     "Unmanaged eight-port gigabit desktop switch."),
    ("Wi-Fi 6 Router", "NET-RT-001", "Networking", "NetPro", "16500.00", "23500.00", 3, "out",
     "Dual-band Wi-Fi 6 router for small offices."),
    ("RJ45 Connectors (Pack of 100)", "NET-RJ-001", "Networking", "NetPro", "950.00", "1550.00", 20, "healthy",
     "Cat6 RJ45 plugs in a pack of one hundred."),
    ("Cable Management Tray", "NET-CM-001", "Networking", "NetPro", "2200.00", "3400.00", 8, "low",
     "Under-desk steel cable management tray."),
    ("1TB External SSD", "STO-SD-001", "Storage", "DataStore", "19500.00", "27000.00", 5, "healthy",
     "Portable USB-C solid-state drive, 1 TB."),
    ("128GB USB Flash Drive", "STO-US-001", "Storage", "DataStore", "2200.00", "3500.00", 20, "healthy",
     "USB 3.2 flash drive with metal housing."),
    ("4TB NAS Hard Drive", "STO-HD-001", "Storage", "DataStore", "38000.00", "49500.00", 3, "healthy",
     "Enterprise NAS hard drive, 4 TB."),
    ("SD Card 64GB", "STO-SC-001", "Storage", "DataStore", "1800.00", "2900.00", 15, "out",
     "UHS-I SDXC memory card, 64 GB."),
    ("MicroSD Card 32GB", "STO-MC-001", "Storage", "DataStore", "950.00", "1600.00", 20, "healthy",
     "MicroSDHC card with adapter, 32 GB."),
]

OUT_REASONS = [
    "Sale",
    "Internal use",
    "Damaged goods",
    "Return to supplier",
]

ADJUSTMENT_REASONS = [
    "Annual physical stock count",
    "Cycle count variance",
    "Damaged goods write-off",
    "Data entry correction",
]


def split_total(total: int, parts: int) -> list[int]:
    """Split a positive integer into positive parts."""
    parts = max(1, min(parts, total))
    if parts == 1:
        return [total]
    cuts = sorted(random.sample(range(1, total), parts - 1))
    values = []
    previous = 0
    for cut in cuts:
        values.append(cut - previous)
        previous = cut
    values.append(total - previous)
    return values


def final_stock_for(product: dict, index: int) -> int:
    minimum = product["minimum"]
    if product["status"] == "out":
        return 0
    if product["status"] == "low":
        return max(1, minimum - 1 - (index % 3))
    return minimum + 12 + (index * 5) % 18


def ensure_lookups() -> tuple[dict, dict, int, int]:
    created_categories = 0
    created_suppliers = 0

    category_map = {
        category["category_name"].lower(): category["id"]
        for category in database.list_categories()
    }
    for name, description in CATEGORIES:
        key = name.lower()
        if key not in category_map:
            category_map[key] = database.create_category(name, description)
            created_categories += 1

    supplier_map = {
        supplier["supplier_name"].lower(): supplier["id"]
        for supplier in database.list_supplier_options()
    }
    for name, email, phone, address in SUPPLIERS:
        key = name.lower()
        if key not in supplier_map:
            supplier_map[key] = database.create_supplier(
                name, email=email, phone=phone, address=address
            )
            created_suppliers += 1

    return category_map, supplier_map, created_categories, created_suppliers


def seed_demo_data() -> dict:
    random.seed(RANDOM_SEED)
    today = date.today()

    category_map, supplier_map, new_categories, new_suppliers = ensure_lookups()
    existing_skus = {
        product["sku"].upper() for product in database.list_product_options()
    }

    products_added = 0
    products_skipped = 0
    movements_added = 0

    for index, (
        name,
        sku,
        category_name,
        supplier_name,
        purchase_price,
        selling_price,
        minimum,
        status,
        description,
    ) in enumerate(PRODUCTS):
        if sku.upper() in existing_skus:
            products_skipped += 1
            continue

        final_stock = final_stock_for({"minimum": minimum, "status": status}, index)
        maximum = max(minimum + 40, final_stock + 20)

        adjusted = index % 3 == 0
        if adjusted:
            if final_stock >= 3 and index % 6 == 0:
                intermediate = final_stock - 2  # adjustment will add 2
            else:
                intermediate = final_stock + 2  # adjustment will remove 2
        else:
            intermediate = final_stock

        out_total = random.randint(8, 30)
        in_total = intermediate + out_total
        in_parts = split_total(in_total, random.randint(1, 3))
        out_parts = split_total(out_total, random.randint(1, 3))

        in_count = len(in_parts)
        # Keep one receipt inside the last seven days so the dashboard chart
        # shows both directions; the remaining receipts are older.
        recent_in_offset = random.randint(4, 6)
        older_needed = in_count - 1
        older_offsets = (
            random.sample(range(recent_in_offset + 2, 56), older_needed)
            if older_needed
            else []
        )
        in_offsets = sorted(
            [recent_in_offset] + older_offsets, reverse=True
        )
        out_count = len(out_parts)
        out_offsets = sorted(
            random.sample(range(0, recent_in_offset), out_count), reverse=True
        )

        earliest_offset = max(in_offsets)
        created_date = (today - timedelta(days=earliest_offset + 1)).isoformat()

        product_id = database.create_product(
            {
                "product_name": name,
                "sku": sku,
                "category_id": category_map[category_name.lower()],
                "supplier_id": supplier_map[supplier_name.lower()],
                "description": description,
                "purchase_price": Decimal(purchase_price),
                "selling_price": Decimal(selling_price),
                "minimum_stock": minimum,
                "maximum_stock": maximum,
            },
            initial_stock=0,
            created_at=created_date,
        )
        products_added += 1

        supplier_id = supplier_map[supplier_name.lower()]

        for part_index, quantity in enumerate(in_parts, start=1):
            movement_date = (today - timedelta(days=in_offsets[part_index - 1])).isoformat()
            database.record_stock_in(
                product_id,
                quantity,
                movement_date,
                supplier_id=supplier_id,
                reference_number=f"GRN-{sku}-{part_index:02d}",
                notes="Demo receipt",
            )
            movements_added += 1

        for part_index, quantity in enumerate(out_parts, start=1):
            movement_date = (today - timedelta(days=out_offsets[part_index - 1])).isoformat()
            database.record_stock_out(
                product_id,
                quantity,
                movement_date,
                reason=random.choice(OUT_REASONS),
                reference_number=f"SO-{sku}-{part_index:02d}",
                notes="Demo issue",
            )
            movements_added += 1

        if adjusted:
            database.record_stock_adjustment(
                product_id,
                final_stock,
                today.isoformat(),
                reason=random.choice(ADJUSTMENT_REASONS),
                reference_number=f"ADJ-{sku}",
                notes="Demo physical count correction",
            )
            movements_added += 1

        seeded_product = database.get_product(product_id)
        if seeded_product["current_stock"] != final_stock:
            raise RuntimeError(
                f"Demo stock mismatch for {sku}: "
                f"expected {final_stock}, got {seeded_product['current_stock']}"
            )

    return {
        "new_categories": new_categories,
        "new_suppliers": new_suppliers,
        "products_added": products_added,
        "products_skipped": products_skipped,
        "movements_added": movements_added,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed the Inventory Management System demo database."
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop all existing records and reseed the database.",
    )
    args = parser.parse_args()

    app = create_app()
    with app.app_context():
        if args.reset:
            database.reset_database()
            print("Existing inventory data was reset.\n")

        summary = seed_demo_data()
        stats = database.dashboard_stats()
        movement_count = database.get_db().execute(
            "SELECT COUNT(*) FROM stock_movements"
        ).fetchone()[0]

        print("Demo data ready.")
        print(f"  Categories added : {summary['new_categories']}")
        print(f"  Suppliers added  : {summary['new_suppliers']}")
        print(f"  Products added   : {summary['products_added']}")
        print(f"  Products skipped : {summary['products_skipped']}")
        print(f"  Movements added  : {summary['movements_added']}")
        print(f"  Total movements  : {movement_count}")
        print()
        print("Current inventory summary")
        print(f"  Products          : {stats['total_products']}")
        print(f"  Stock units       : {stats['total_stock']:,}")
        print(f"  Low stock         : {stats['low_stock_count']}")
        print(f"  Out of stock      : {stats['out_of_stock_count']}")
        print(f"  Inventory value   : Rs. {stats['inventory_value']:,.2f}")
        print(f"  Retail value      : Rs. {stats['retail_value']:,.2f}")


if __name__ == "__main__":
    main()
