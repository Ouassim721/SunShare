"""CommunityBatteryAgent : la batterie partagée du quartier (F6, F9, F11).

Participe à P2 (elle restitue midi le soir), P4 (elle sert d'abord les foyers prioritaires) et P8
(elle garde une réserve pour un blackout). [Cours SMA — agent cognitif]
"""

from __future__ import annotations

from sunshare.agents.base import Action, EnergyAgent, StepContext, StorageDecision
from sunshare.energy.battery import Battery
from sunshare.market.orders import EPSILON, Order


class CommunityBatteryAgent(EnergyAgent):
    """Achète le surplus bon marché à midi, le revend à la pointe, les foyers prioritaires d'abord."""

    def __init__(self, model) -> None:
        cfg = model.settings.community_battery
        soc = max(model.settings.battery.initial_soc, cfg.island_reserve_soc)  # la réserve est déjà là
        battery = Battery.create(model.settings.battery, cfg.capacity_kwh, cfg.power_kw, soc)
        super().__init__(model, "batterie_commune", "Batterie communautaire", battery)
        self.reserve_soc = cfg.island_reserve_soc
        self.priority_need_kwh = 0.0  # besoin moyen des foyers prioritaires par pas (appris en continu)

    @property
    def soc_floor(self) -> float:
        """En temps normal, on garde une réserve ; en îlot, elle est faite pour servir."""
        return self.reserve_soc if self.model.grid.available else self.battery.min_soc

    def decide_storage(self, ctx: StepContext) -> None:
        """Charger quand la rue déborde de soleil, vendre à la pointe ou si le transformateur fatigue."""
        if self.model.aggregator:  # C3 : la batterie commune obéit, elle aussi, au chef central
            self.decision = self.model.aggregator.decide(self, ctx)
            return
        net = self.model.street_net_kwh  # production - consommation du quartier, vue au transformateur
        if ctx.period == "pointe" or ctx.congestion_fee > 0:
            self.decision = StorageDecision(Action.SELL, reason="heure de pointe")
        elif net > 0:
            self.decision = StorageDecision(Action.CHARGE, reason="le quartier a du soleil en trop")
        elif self.model.solidarity_uses_battery:
            self.decision = StorageDecision(Action.SELL, reason="soutien aux foyers prioritaires")
        else:
            self.decision = StorageDecision(Action.WAIT, reason="j'attends la pointe")

    def market_offer(self, ctx: StepContext) -> float:
        """Énergie offerte au marché, après avoir réservé les besoins des foyers prioritaires."""
        offer = self.position.battery_offer
        if not self.model.solidarity_uses_battery:
            return offer
        if ctx.period != "pointe" and ctx.congestion_fee == 0:
            return 0.0  # hors pointe, elle ne sert que la solidarité
        clock = self.model.clock
        steps_until_sun = clock.steps_per_day - clock.slot(ctx.step) + 8  # jusqu'à ~9 h demain
        stored = self.battery.max_discharge(1000.0, self.soc_floor)
        return min(offer, max(0.0, stored - self.priority_need_kwh * steps_until_sun))

    def make_orders(self, ctx: StepContext) -> list[Order]:
        cfg = self.model.settings
        evening = self.model.grid.retail_price(cfg.tariff.peak_hours[0])
        buy_limit = 0.5 * (cfg.battery.round_trip_efficiency * evening - cfg.battery.wear_cost)
        sell_limit = cfg.battery.wear_cost + buy_limit / cfg.battery.round_trip_efficiency
        orders = [
            Order(self.id, "achat", self.position.storage_wish, buy_limit, "stockage"),
            Order(self.id, "vente", self.market_offer(ctx), min(sell_limit, 0.95 * ctx.retail), "batterie"),
        ]
        return [o for o in orders if o.kwh > EPSILON]
