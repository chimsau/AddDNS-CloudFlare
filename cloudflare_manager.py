#!/usr/bin/env python3
"""
Cloudflare Email Routing Manager - Web Backend
Converted from PyQt5 desktop application to web backend
"""

import os
import json
import time
import threading
from typing import Tuple, List, Optional
import requests

# Configuration
CLOUDFLARE_API = "https://api.cloudflare.com/client/v4"
CLOUDFLARE_MX = [
    ("route1.mx.cloudflare.net", 12),
    ("route2.mx.cloudflare.net", 36),
    ("route3.mx.cloudflare.net", 99),
]
SPF_TXT = "v=spf1 include:_spf.mx.cloudflare.net ~all"


class ProcessingSignals:
    """Base class for processing signals"""
    
    def emit_log(self, message: str):
        """Emit a log message"""
        pass
    
    def emit_progress(self, current: int, total: int):
        """Emit progress update"""
        pass
    
    def emit_row(self, row_data: dict):
        """Emit result row data"""
        pass
    
    def emit_finished(self):
        """Emit processing finished signal"""
        pass

class CloudflareManager:
    """Manages Cloudflare API operations for email routing"""
    
    def __init__(self, domains: List[str], email: str, api_key: str, 
                 dest_email: str, signals: ProcessingSignals):
        self.domains = domains
        self.email = email
        self.api_key = api_key
        self.dest_email = dest_email
        self.signals = signals
        self.total = len(domains)
        self.current = 0
        self._stop_requested = False

    def headers(self) -> dict:
        """Get API headers for Cloudflare requests"""
        # Support both Global API Key (email+key) and API Token (bearer)
        if not self.email.strip() and self.api_key.strip():
            return {
                "Authorization": f"Bearer {self.api_key.strip()}", 
                "Content-Type": "application/json"
            }
        return {
            "X-Auth-Email": self.email, 
            "X-Auth-Key": self.api_key, 
            "Content-Type": "application/json"
        }

    def get_zone(self, domain: str) -> dict:
        """Get zone information for domain"""
        try:
            r = requests.get(
                f"{CLOUDFLARE_API}/zones?name={domain}", 
                headers=self.headers(), 
                timeout=20
            )
            return r.json()
        except Exception as e:
            self.signals.emit_log(f"❌ get_zone error for {domain}: {e}")
            return {}

    def create_zone(self, domain: str) -> dict:
        """Create new zone for domain"""
        try:
            payload = {"name": domain, "jump_start": False}
            r = requests.post(
                f"{CLOUDFLARE_API}/zones", 
                headers=self.headers(), 
                json=payload, 
                timeout=25
            )
            return r.json()
        except Exception as e:
            self.signals.emit_log(f"❌ create_zone exception for {domain}: {e}")
            return {}

    def enable_email_routing_dns(self, zone_id: str) -> bool:
        """Enable Email Routing DNS (adds MX+SPF records)"""
        try:
            r = requests.post(
                f"{CLOUDFLARE_API}/zones/{zone_id}/email/routing/dns", 
                headers=self.headers(), 
                timeout=20
            )
            data = r.json()
            if data.get("success"):
                self.signals.emit_log(f"🔵 Email Routing DNS enabled for zone {zone_id}")
                return True
            else:
                self.signals.emit_log(f"⚠️ enable_email_routing_dns response: {data.get('errors')}")
                return False
        except Exception as e:
            self.signals.emit_log(f"❌ enable_email_routing_dns exception: {e}")
            return False

    def list_account_destinations(self, account_id: str) -> List[dict]:
        """List email destinations in account"""
        try:
            r = requests.get(
                f"{CLOUDFLARE_API}/accounts/{account_id}/email/routing/addresses", 
                headers=self.headers(), 
                timeout=20
            )
            data = r.json()
            if data.get("success"):
                return data.get("result", [])
            return []
        except Exception as e:
            self.signals.emit_log(f"❌ list_account_destinations error: {e}")
            return []

    def create_destination(self, account_id: str, dest_email: str) -> dict:
        """Create email destination in account"""
        try:
            payload = {"email": dest_email}
            r = requests.post(
                f"{CLOUDFLARE_API}/accounts/{account_id}/email/routing/addresses", 
                headers=self.headers(), 
                json=payload, 
                timeout=20
            )
            return r.json()
        except Exception as e:
            self.signals.emit_log(f"❌ create_destination exception: {e}")
            return {}

    def set_catchall_rule(self, zone_id: str, dest_email: str) -> dict:
        """Set catch-all forwarding rule for zone"""
        try:
            payload = {
                "actions": [{"type": "forward", "value": [dest_email]}],
                "enabled": True,
                "matchers": [{"type": "all"}],
                "name": f"Forward all to {dest_email}"
            }
            r = requests.put(
                f"{CLOUDFLARE_API}/zones/{zone_id}/email/routing/rules/catch_all", 
                headers=self.headers(), 
                json=payload, 
                timeout=20
            )
            return r.json()
        except Exception as e:
            self.signals.emit_log(f"❌ set_catchall_rule exception: {e}")
            return {}

    def list_dns_records(self, zone_id: str) -> List[dict]:
        """List DNS records for zone"""
        try:
            r = requests.get(
                f"{CLOUDFLARE_API}/zones/{zone_id}/dns_records", 
                headers=self.headers(), 
                timeout=20
            )
            data = r.json()
            if data.get("success"):
                return data.get("result", [])
            return []
        except Exception as e:
            self.signals.emit_log(f"❌ list_dns_records error: {e}")
            return []

    def delete_dns_record(self, zone_id: str, record_id: str):
        """Delete DNS record"""
        try:
            requests.delete(
                f"{CLOUDFLARE_API}/zones/{zone_id}/dns_records/{record_id}", 
                headers=self.headers(), 
                timeout=15
            )
        except Exception as e:
            self.signals.emit_log(f"⚠️ delete_dns_record error id {record_id}: {e}")

    def add_mx_txt_manual(self, zone_id: str, domain: str):
        """Manually add MX and TXT records"""
        # Add MX records
        for host, prio in CLOUDFLARE_MX:
            payload = {
                "type": "MX", 
                "name": domain, 
                "content": host, 
                "priority": prio, 
                "ttl": 3600, 
                "proxied": False
            }
            try:
                requests.post(
                    f"{CLOUDFLARE_API}/zones/{zone_id}/dns_records", 
                    headers=self.headers(), 
                    json=payload, 
                    timeout=12
                )
            except Exception as e:
                self.signals.emit_log(f"⚠️ add_mx error: {e}")
        
        # Add SPF TXT record
        try:
            payload = {
                "type": "TXT", 
                "name": domain, 
                "content": SPF_TXT, 
                "ttl": 3600
            }
            requests.post(
                f"{CLOUDFLARE_API}/zones/{zone_id}/dns_records", 
                headers=self.headers(), 
                json=payload, 
                timeout=12
            )
        except Exception as e:
            self.signals.emit_log(f"⚠️ add_txt error: {e}")

    def get_nameservers(self, zone_id: str) -> Tuple[str, str]:
        """Get nameservers for zone"""
        try:
            r = requests.get(
                f"{CLOUDFLARE_API}/zones/{zone_id}", 
                headers=self.headers(), 
                timeout=15
            )
            data = r.json()
            if data.get("success"):
                ns = data["result"].get("name_servers", [])
                ns1 = ns[0] if len(ns) > 0 else ""
                ns2 = ns[1] if len(ns) > 1 else ""
                return ns1, ns2
        except Exception as e:
            self.signals.emit_log(f"❌ get_nameservers error: {e}")
        return "", ""

    def process_domain(self, domain: str):
        """Process a single domain"""
        if self._stop_requested:
            return
            
        self.signals.emit_log(f"🔄 Processing domain: {domain}")
        
        # 1) Check if zone exists or create it
        z = self.get_zone(domain)
        zone_id = ""
        account_id = ""
        
        if z and z.get("success") and z.get("result"):
            zone_id = z["result"][0]["id"]
            account_id = z["result"][0]["account"]["id"]
            self.signals.emit_log(f"ℹ️ Found zone_id {zone_id} (account {account_id}) for {domain}")
        else:
            # Create zone
            self.signals.emit_log(f"➕ Creating zone for {domain} ...")
            c = self.create_zone(domain)
            if c and c.get("success"):
                zone_id = c["result"]["id"]
                account_id = c["result"]["account"]["id"]
                self.signals.emit_log(f"✅ Zone created: {zone_id}")
                time.sleep(1.0)
            else:
                error_msg = c.get('errors') if c else 'no response'
                self.signals.emit_log(f"❌ Failed to create zone for {domain}: {error_msg}")
                self.signals.emit_row({
                    "domain": domain, 
                    "ns1": "", 
                    "ns2": "", 
                    "forward_to": self.dest_email, 
                    "status": "Zone create failed", 
                    "color": "#c0392b"
                })
                return

        # 2) Enable email routing DNS
        enabled = self.enable_email_routing_dns(zone_id)
        if not enabled:
            # Fallback: manually reset MX/TXT records
            self.signals.emit_log("⚠️ enable_email_routing_dns failed — will manually reset MX/TXT")
            recs = self.list_dns_records(zone_id)
            for rec in recs:
                if rec.get("type") in ("MX", "TXT") and rec.get("name") in (domain, f"{domain}"):
                    self.delete_dns_record(zone_id, rec.get("id"))
                    self.signals.emit_log(f"🔴 Deleted record id {rec.get('id')} ({rec.get('type')})")
            self.add_mx_txt_manual(zone_id, domain)

        # 3) Ensure destination exists in account
        if account_id:
            dests = self.list_account_destinations(account_id)
            found = None
            for d in dests:
                if d.get("email", "").lower() == self.dest_email.lower():
                    found = d
                    break
            
            if found:
                self.signals.emit_log(f"ℹ️ Destination {self.dest_email} already exists (account).")
            else:
                self.signals.emit_log(f"➕ Creating destination {self.dest_email} in account {account_id} ...")
                out = self.create_destination(account_id, self.dest_email)
                if out.get("success"):
                    self.signals.emit_log(f"✅ Destination created (verification email sent): {self.dest_email}")
                else:
                    errs = out.get("errors")
                    self.signals.emit_log(f"⚠️ create_destination response: {errs}")
        else:
            self.signals.emit_log("⚠️ account_id missing for zone — cannot manage destinations via accounts API")

        # 4) Create/update catch-all rule
        self.signals.emit_log(f"🔁 Setting catch-all forwarding for {domain} -> {self.dest_email} ...")
        rule_resp = self.set_catchall_rule(zone_id, self.dest_email)
        if rule_resp.get("success") is True or rule_resp.get("result"):
            self.signals.emit_log(f"✅ Catch-all rule set for {domain}")
        else:
            self.signals.emit_log(f"⚠️ set_catchall_rule response: {rule_resp.get('errors')}")

        # 5) Get nameservers and emit result
        ns1, ns2 = self.get_nameservers(zone_id)
        self.signals.emit_row({
            "domain": domain, 
            "ns1": ns1, 
            "ns2": ns2, 
            "forward_to": self.dest_email, 
            "status": "OK", 
            "color": "#27ae60"
        })

    def process_all_domains(self):
        """Process all domains in the list"""
        try:
            for i, domain in enumerate(self.domains):
                if self._stop_requested:
                    break
                    
                self.current = i + 1
                self.signals.emit_progress(self.current, self.total)
                
                self.process_domain(domain)
                
                # Small delay between domains to avoid rate limiting
                if i < len(self.domains) - 1:
                    time.sleep(0.5)
                    
        except Exception as e:
            self.signals.emit_log(f"❌ Fatal error during processing: {e}")
        finally:
            self.signals.emit_finished()

    def stop(self):
        """Request processing to stop"""
        self._stop_requested = True
