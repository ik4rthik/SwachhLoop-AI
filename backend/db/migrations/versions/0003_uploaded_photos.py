"""uploaded photos next to the camera photo

The existing photo columns hold the photo taken with the live camera. These
hold a photo that was added from the person's device, so the two stay apart.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-25
"""

import sqlalchemy as sa
from alembic import op

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

COLUMNS = (
    ('complaints', 'extra_image_url'),
    ('cleaning_tasks', 'after_extra_image_url'),
    ('complaint_rechecks', 'extra_image_url'),
)


def upgrade() -> None:
    for table, column in COLUMNS:
        op.add_column(table, sa.Column(column, sa.String(length=500), nullable=True))


def downgrade() -> None:
    for table, column in reversed(COLUMNS):
        op.drop_column(table, column)
