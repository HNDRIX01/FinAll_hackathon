"""Partner registry: resolves a Partner row to its adapter. Live adapters are refused."""

from __future__ import annotations

from app.core.errors import ProviderUnavailable, ValidationFailed
from app.models import Partner
from app.services.partners.adapters import (
    DeliveryPartnerAdapter,
    MockDeliveryAdapter,
    MockSupplierAdapter,
    SupplierPartnerAdapter,
)

# Synthetic demo partner catalogue (seeded into the partners table).
DEMO_PARTNERS = [
    {"id": "mock-delivery-sdx", "kind": "delivery", "adapter": "mock_delivery",
     "display_name": "Synthetic Delivery Express (SIMULATED courier)",
     "description": "Mock cash-on-delivery courier. Synthetic records only; not a real company or API."},
    {"id": "mock-supplier-fst", "kind": "supplier", "adapter": "mock_supplier",
     "display_name": "Fournisseur Synthetique Textile (SIMULATED supplier)",
     "description": "Mock textile supplier with invoices and payment allocations. Synthetic only."},
    {"id": "mock-supplier-ges", "kind": "supplier", "adapter": "export_only",
     "display_name": "Grossiste Emballages Synthetique (SIMULATED, CSV export only)",
     "description": "Known supplier without connector; merchant uploads its CSV export."},
]

DEMO_ISSUERS = [
    {"name": "Fournisseur Synthetique Textile (SIMULATED)", "tax_identifier": "SYN-FST-0001",
     "partner_id": "mock-supplier-fst"},
    {"name": "Grossiste Emballages Synthetique (SIMULATED)", "tax_identifier": "SYN-GES-0002",
     "partner_id": "mock-supplier-ges"},
    {"name": "Imprimerie Synthetique du Sahel (SIMULATED)", "tax_identifier": "SYN-ISS-0003",
     "partner_id": None},
]

# Test hook: replace an adapter (e.g. unavailable partner or malformed fixture).
ADAPTER_OVERRIDES: dict[str, object] = {}


def get_adapter(partner: Partner) -> DeliveryPartnerAdapter | SupplierPartnerAdapter:
    if partner.id in ADAPTER_OVERRIDES:
        return ADAPTER_OVERRIDES[partner.id]  # type: ignore[return-value]
    if partner.environment != "mock" or partner.live_enabled:
        raise ProviderUnavailable("Live partner adapters are disabled in Phase 1 (synthetic demo only)")
    if partner.adapter == "mock_delivery":
        return MockDeliveryAdapter(partner.id)
    if partner.adapter == "mock_supplier":
        return MockSupplierAdapter(partner.id)
    raise ValidationFailed(f"Partner {partner.id} has no connector; upload its export instead")
