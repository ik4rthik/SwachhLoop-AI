"""deadlines, escalation and citizen rechecks

Reports that are already open get no deadline, so they are not all escalated at
once. Reports that are already resolved can be rechecked from their last change.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25
"""

import sqlalchemy as sa
from alembic import op

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

TIMES = ('due_at', 'escalated_at', 'resolved_at', 'citizen_confirmed_at')
COUNTS = ('missed_deadlines', 'reopened_count')


def upgrade() -> None:
    for name in TIMES:
        op.add_column('complaints', sa.Column(name, sa.DateTime(timezone=True), nullable=True))
    for name in COUNTS:
        op.add_column('complaints', sa.Column(name, sa.Integer(), server_default='0', nullable=False))
    op.create_index(op.f('ix_complaints_due_at'), 'complaints', ['due_at'], unique=False)
    op.execute("UPDATE complaints SET resolved_at = updated_at WHERE status = 'RESOLVED'")

    op.create_table('complaint_rechecks',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('complaint_id', sa.Integer(), nullable=False),
        sa.Column('still_there', sa.Boolean(), nullable=False),
        sa.Column('note', sa.Text(), nullable=True),
        sa.Column('image_url', sa.String(length=500), nullable=True),
        sa.Column('after_image_url', sa.String(length=500), nullable=True),
        sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['complaint_id'], ['complaints.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_complaint_rechecks_id'), 'complaint_rechecks', ['id'], unique=False)
    op.create_index(op.f('ix_complaint_rechecks_complaint_id'), 'complaint_rechecks', ['complaint_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_complaint_rechecks_complaint_id'), table_name='complaint_rechecks')
    op.drop_index(op.f('ix_complaint_rechecks_id'), table_name='complaint_rechecks')
    op.drop_table('complaint_rechecks')
    op.drop_index(op.f('ix_complaints_due_at'), table_name='complaints')
    for name in (*COUNTS, *reversed(TIMES)):
        op.drop_column('complaints', name)
