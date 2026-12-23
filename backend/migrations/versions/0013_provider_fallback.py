"""Persist sanitized provider fallback reasons on processing jobs."""

import sqlalchemy as sa
from alembic import op

revision = "0013_provider_fallback"
down_revision = "0012_approval_threshold"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("processing_jobs", sa.Column("provider_fallback_reason", sa.String(64)))
    op.execute(
        """
        UPDATE processing_jobs AS jobs
        SET provider_fallback_reason = results.notes
        FROM extraction_results AS results
        WHERE jobs.organization_id = results.organization_id
          AND jobs.document_version_id = results.document_version_id
          AND results.provider = 'local'
          AND results.notes IN (
            'provider_rate_limit', 'provider_timeout', 'provider_invalid_json',
            'provider_invalid_fields', 'provider_invalid_response', 'provider_opt_in_off',
            'provider_transport_error', 'provider_unavailable', 'provider_request_rejected',
            'provider_not_configured'
          )
        """
    )


def downgrade() -> None:
    op.drop_column("processing_jobs", "provider_fallback_reason")
