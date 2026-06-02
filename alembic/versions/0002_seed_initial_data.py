"""Seed initial reference data.

Revision ID: 0002
Revises: 0001
Create Date: 2026-06-02 00:00:00.000000
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: str | None = "0001"
branch_labels = None
depends_on = None


service_types_table = sa.table(
    "service_types",
    sa.column("id", sa.Integer()),
    sa.column("name", sa.String(length=255)),
    sa.column("duration_minutes", sa.Integer()),
)

dealerships_table = sa.table(
    "dealerships",
    sa.column("id", sa.Integer()),
    sa.column("name", sa.String(length=255)),
    sa.column("timezone", sa.String(length=64)),
)

customers_table = sa.table(
    "customers",
    sa.column("id", sa.Integer()),
    sa.column("external_id", sa.String(length=255)),
)

vehicles_table = sa.table(
    "vehicles",
    sa.column("id", sa.Integer()),
    sa.column("customer_id", sa.Integer()),
    sa.column("make", sa.String(length=100)),
    sa.column("model", sa.String(length=100)),
    sa.column("year", sa.Integer()),
)

service_bays_table = sa.table(
    "service_bays",
    sa.column("id", sa.Integer()),
    sa.column("dealership_id", sa.Integer()),
    sa.column("name", sa.String(length=100)),
    sa.column("is_active", sa.Boolean()),
)

technicians_table = sa.table(
    "technicians",
    sa.column("id", sa.Integer()),
    sa.column("dealership_id", sa.Integer()),
    sa.column("name", sa.String(length=255)),
    sa.column("is_active", sa.Boolean()),
)

technician_qualifications_table = sa.table(
    "technician_qualifications",
    sa.column("technician_id", sa.Integer()),
    sa.column("service_type_id", sa.Integer()),
)


def upgrade() -> None:
    op.bulk_insert(
        service_types_table,
        [
            {"id": 1, "name": "Oil Change", "duration_minutes": 60},
            {"id": 2, "name": "Tire Rotation", "duration_minutes": 45},
            {"id": 3, "name": "Brake Inspection", "duration_minutes": 90},
        ],
    )
    op.bulk_insert(
        dealerships_table,
        [
            {"id": 1, "name": "Downtown Auto", "timezone": "America/New_York"},
            {"id": 2, "name": "Lakeside Motors", "timezone": "America/Chicago"},
        ],
    )
    op.bulk_insert(
        customers_table,
        [
            {"id": 42, "external_id": "customer-42"},
            {"id": 43, "external_id": "customer-43"},
        ],
    )
    op.bulk_insert(
        vehicles_table,
        [
            {"id": 1, "customer_id": 42, "make": "Toyota", "model": "Camry", "year": 2020},
            {"id": 2, "customer_id": 42, "make": "Honda", "model": "CR-V", "year": 2022},
            {"id": 3, "customer_id": 43, "make": "Ford", "model": "F-150", "year": 2019},
        ],
    )
    op.bulk_insert(
        service_bays_table,
        [
            {"id": 1, "dealership_id": 1, "name": "Bay A", "is_active": True},
            {"id": 2, "dealership_id": 1, "name": "Bay B", "is_active": True},
            {"id": 3, "dealership_id": 2, "name": "Bay 1", "is_active": True},
            {"id": 4, "dealership_id": 2, "name": "Bay 2", "is_active": False},
        ],
    )
    op.bulk_insert(
        technicians_table,
        [
            {"id": 1, "dealership_id": 1, "name": "Alice", "is_active": True},
            {"id": 2, "dealership_id": 1, "name": "Bob", "is_active": True},
            {"id": 3, "dealership_id": 2, "name": "Carol", "is_active": True},
            {"id": 4, "dealership_id": 2, "name": "Dan", "is_active": False},
        ],
    )
    op.bulk_insert(
        technician_qualifications_table,
        [
            {"technician_id": 1, "service_type_id": 1},
            {"technician_id": 1, "service_type_id": 2},
            {"technician_id": 2, "service_type_id": 2},
            {"technician_id": 2, "service_type_id": 3},
            {"technician_id": 3, "service_type_id": 1},
            {"technician_id": 3, "service_type_id": 3},
        ],
    )

    op.execute("SELECT setval('service_types_id_seq', 3, true)")
    op.execute("SELECT setval('dealerships_id_seq', 2, true)")
    op.execute("SELECT setval('customers_id_seq', 43, true)")
    op.execute("SELECT setval('vehicles_id_seq', 3, true)")
    op.execute("SELECT setval('service_bays_id_seq', 4, true)")
    op.execute("SELECT setval('technicians_id_seq', 4, true)")


def downgrade() -> None:
    op.execute(
        sa.text(
            "DELETE FROM technician_qualifications "
            "WHERE technician_id IN (1, 2, 3) AND service_type_id IN (1, 2, 3)"
        )
    )
    op.execute(sa.text("DELETE FROM technicians WHERE id IN (1, 2, 3, 4)"))
    op.execute(sa.text("DELETE FROM service_bays WHERE id IN (1, 2, 3, 4)"))
    op.execute(sa.text("DELETE FROM vehicles WHERE id IN (1, 2, 3)"))
    op.execute(sa.text("DELETE FROM customers WHERE id IN (42, 43)"))
    op.execute(sa.text("DELETE FROM dealerships WHERE id IN (1, 2)"))
    op.execute(sa.text("DELETE FROM service_types WHERE id IN (1, 2, 3)"))