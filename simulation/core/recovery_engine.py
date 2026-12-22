from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from time import perf_counter

from simulation.core.config_deserializer import deserialize_snapshot
from simulation.core.firewall_engine import FirewallEngine
from simulation.core.network_config import DEFAULT_RULES, ZONES


class RecoveryEngine:
    def __init__(self, firewall, backup_engine):
        self.firewall = firewall
        self.backup_engine = backup_engine
        self.active_incident = None
        self.incident_start = None
        self.incident_at = None
        self._lock = RLock()

    @staticmethod
    def _service_available(firewall):
        return firewall.evaluate(
            ZONES["WAN"].host_ip, ZONES["DMZ"].host_ip, "TCP", 80
        ).action == "ALLOW"

    def check_service(self):
        return self._service_available(self.firewall)

    def create_backup(self, password):
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Another simulation operation is active")
        try:
            if self.active_incident is not None:
                raise RuntimeError("Cannot back up during an active incident")
            return self.backup_engine.create_backup(self.firewall, password)
        finally:
            self._lock.release()

    def simulate_disaster(self, scenario):
        with self._lock:
            if self.active_incident is not None:
                raise RuntimeError("An incident is already active")
            if scenario not in {"DR-01", "DR-02", "DR-03"}:
                raise ValueError("Unknown disaster scenario")
            if (tuple(self.firewall.rules) != DEFAULT_RULES or not self.check_service()
                    or not all(self.firewall.interfaces.values())):
                raise RuntimeError("Healthy baseline required")

            self.incident_start = perf_counter()
            self.incident_at = datetime.now(timezone.utc)
            self.active_incident = scenario
            if scenario == "DR-01":
                self.firewall.set_interface("WAN", False)
            elif scenario == "DR-02":
                self.firewall.remove_rule("WAN_ALLOW_DMZ_HTTP")
            else:
                self.firewall.online = False
                self.firewall.rules.clear()
                for zone in self.firewall.interfaces:
                    self.firewall.set_interface(zone, False)

            return {"scenario": scenario, "status": "INCIDENT_ACTIVE",
                    "service_available": self.check_service(), "rule_count": len(self.firewall.rules)}

    def recover(self, backup_id=None, password=None):
        with self._lock:
            return self._recover(backup_id, password)

    def _recover(self, backup_id, password):
        if self.active_incident is None:
            raise RuntimeError("No active incident")
        scenario = self.active_incident
        recovery_start = perf_counter()
        backup_age = None

        candidate = FirewallEngine() if scenario == "DR-03" else deepcopy(self.firewall)
        if scenario == "DR-01":
            candidate.set_interface("WAN", True)
        else:
            if not backup_id or not password:
                raise ValueError("Backup and password required")
            xml = self.backup_engine.read_backup(backup_id, password)
            created_at, candidate.rules = deserialize_snapshot(xml)
            if created_at > self.incident_at:
                raise ValueError("Backup was made after the incident")
            backup_age = (self.incident_at - created_at).total_seconds()

        if tuple(candidate.rules) != DEFAULT_RULES:
            raise ValueError("Recovery configuration differs from the ordered baseline")
        if not all(candidate.interfaces.values()) or not self._service_available(candidate):
            raise RuntimeError("Recovery candidate is unavailable")
        original = self.firewall
        original_rules = original.rules
        original_wan = original.interfaces["WAN"]
        if scenario == "DR-03":
            self.firewall = candidate
        elif scenario == "DR-02":
            self.firewall.rules = candidate.rules
        else:
            self.firewall.set_interface("WAN", True)
        restored_at = perf_counter()
        if not self.check_service() or tuple(self.firewall.rules) != DEFAULT_RULES:
            self.firewall = original
            original.rules = original_rules
            original.set_interface("WAN", original_wan)
            raise RuntimeError("Recovery verification failed")
        verified_at = perf_counter()

        result = {
            "scenario": scenario,
            "status": "RECOVERY_CONFIRMED",
            "service_available": True,
            "restored_rule_count": len(candidate.rules),
            "rule_integrity": True,
            "observed_outage_seconds": round(restored_at - self.incident_start, 6),
            "verification_elapsed_seconds": round(verified_at - self.incident_start, 6),
            "recovery_duration_seconds": round(restored_at - recovery_start, 6),
            "backup_age_seconds": backup_age,
            "configuration_loss_rules": len(set(DEFAULT_RULES).difference(candidate.rules)),
            "backup_used": scenario != "DR-01",
            "environment": "simulation",
        }
        self.active_incident = self.incident_start = self.incident_at = None
        return result

