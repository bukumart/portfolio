from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import timedelta
from decimal import Decimal

from mrp_planner.domain.models import (
    BomComponent,
    DemandForecast,
    InventoryPolicy,
    MaterialRequirement,
)
from mrp_planner.domain.policies import round_order


class MaterialPlanningService:
    """Explode forecasts through a BOM and calculate time-phased replenishment."""

    def plan(
        self,
        forecasts: Iterable[DemandForecast],
        components: Iterable[BomComponent],
        policies: Iterable[InventoryPolicy],
    ) -> list[MaterialRequirement]:
        bom: dict[tuple[str, str], list[BomComponent]] = defaultdict(list)
        seen_components: set[tuple[str, str, str]] = set()
        for component in components:
            identity = (
                component.organization_id,
                component.finished_item_id,
                component.material_id,
            )
            if identity in seen_components:
                raise ValueError(f"duplicate BOM component: {identity}")
            seen_components.add(identity)
            bom[identity[:2]].append(component)

        policy_rows = list(policies)
        policy_by_key = {
            (p.organization_id, p.location_id, p.material_id): p for p in policy_rows
        }
        if len(policy_by_key) != len(policy_rows):
            raise ValueError("duplicate inventory policy")

        gross: dict[tuple[str, str, str, object], Decimal] = defaultdict(Decimal)
        for forecast in forecasts:
            for component in bom.get((forecast.key.organization_id, forecast.key.item_id), []):
                adjusted = (
                    forecast.quantity
                    * component.quantity_per_unit
                    * (Decimal("1") + component.waste_factor)
                    / component.yield_factor
                )
                key = (
                    forecast.key.organization_id,
                    forecast.key.location_id,
                    component.material_id,
                    forecast.demand_date,
                )
                gross[key] += adjusted

        grouped: dict[tuple[str, str, str], list[tuple[object, Decimal]]] = defaultdict(list)
        for (org, location, material, day), quantity in gross.items():
            grouped[(org, location, material)].append((day, quantity))

        results: list[MaterialRequirement] = []
        for key, dated_requirements in sorted(grouped.items()):
            policy = policy_by_key.get(key, InventoryPolicy(*key))
            available = policy.on_hand + policy.scheduled_receipts
            for requirement_date, gross_quantity in sorted(dated_requirements):
                shortage = max(Decimal("0"), gross_quantity + policy.safety_stock - available)
                planned = round_order(
                    shortage, policy.minimum_order_quantity, policy.order_multiple
                )
                available = available + planned - gross_quantity
                results.append(
                    MaterialRequirement(
                        *key,
                        requirement_date=requirement_date,
                        release_date=requirement_date - timedelta(days=policy.lead_time_days),
                        gross_quantity=gross_quantity,
                        planned_order_quantity=planned,
                        projected_on_hand=available,
                    )
                )
        return results
