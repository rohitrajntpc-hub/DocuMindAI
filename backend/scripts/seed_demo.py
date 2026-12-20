"""Create locally generated invoice fixtures and optionally seed a demo organization."""

import argparse
import hashlib
import io
from pathlib import Path

import pymupdf
from PIL import Image, ImageEnhance, ImageFilter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents.service import upload
from app.identity.models import Membership, Organization
from app.identity.repository import engine, user_for_email
from app.settings import Settings


def invoice_pdf(number: int) -> bytes:
    contents = (
        "INVOICE\nVendor: Sample Office Supplies\nInvoice Date: 2026-10-01\n"
        f"Invoice Number: DEMO-{number:03d}\nSubtotal: 1000.00\n"
        "Tax Amount: 180.00\nCGST: 90.00\nSGST: 90.00\n"
        "Total: 1180.00\nCurrency: INR\nPayment Terms: 30 days"
    )
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((55, 55), contents, fontsize=13)
        return pdf.tobytes()


def render(pdf_bytes: bytes, *, degraded: bool) -> bytes:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
        pixmap = pdf[0].get_pixmap(matrix=pymupdf.Matrix(2, 2))
        with Image.open(io.BytesIO(pixmap.tobytes("png"))) as image:
            if not degraded:
                buffer = io.BytesIO()
                image.save(buffer, "PNG")
                return buffer.getvalue()
            faded = ImageEnhance.Contrast(image.convert("L")).enhance(0.7)
            rotated = faded.rotate(1.2, expand=False, fillcolor=245)
            buffer = io.BytesIO()
            rotated.filter(ImageFilter.GaussianBlur(0.6)).save(buffer, "PNG")
            return buffer.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    parser.add_argument("--seed-email")
    args = parser.parse_args()
    args.fixtures.mkdir(parents=True, exist_ok=True)
    pdf = invoice_pdf(1)
    assets = [
        ("demo-invoice.pdf", pdf),
        ("demo-invoice.png", render(pdf, degraded=False)),
        ("demo-invoice-degraded.png", render(pdf, degraded=True)),
    ]
    for name, data in assets:
        path = args.fixtures / name
        if not path.exists():
            path.write_bytes(data)
        print(name, hashlib.sha256(path.read_bytes()).hexdigest()[:12])
    if args.seed_email:
        with Session(engine()) as db:
            user = user_for_email(db, args.seed_email.casefold())
            if user is None or not user.verified:
                parser.error("--seed-email must refer to an existing verified user")
            existing = db.scalar(
                select(Organization.id)
                .join(Membership, Membership.organization_id == Organization.id)
                .where(Membership.user_id == user.id, Organization.name == "DocuMind Demo")
            )
            if existing:
                print("Demo organization already exists for this account")
                return
            organization = Organization(name="DocuMind Demo")
            db.add(organization)
            db.flush()
            db.add(
                Membership(organization_id=organization.id, user_id=user.id, role_name="org_admin")
            )
            for name, data in assets:
                upload(db, Settings(), organization.id, user.id, name, io.BytesIO(data))
            print(f"Demo organization created with {len(assets)} documents")


if __name__ == "__main__":
    main()
