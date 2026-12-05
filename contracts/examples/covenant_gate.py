# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }
"""CovenantGate: an example consumer of FigureLock (Brilliant Nodes, December 2026).

"Pay only if revenue is at least X." A funder escrows test GEN for a payee. The condition
is a FigureLock reading: settle() reads it with gl.get_contract_at(...).view().get_value(id)
and pays the payee if the reading is OK, an AMOUNT, in the agreed currency, not expired and
at least the threshold (compared as integers in minor units); if the reading is OK but below
the threshold, the funder gets the escrow back. An ABSTAIN, UNREADABLE or PENDING reading
keeps the gate open until its deadline, then the funder gets the escrow back.

This contract makes no model call and fetches no page: the judgment lives in FigureLock,
the money lives here. Payouts are credited and sent with withdraw() (the pattern of MAC Desk).
Against griefing (a funder who triggers reads before the page is published so that the
abstentions run out the clock), the FigureLock request should name the payee in `readers`
or be made by the payee: FigureLock then lets only them read.
Test GEN only.
"""
import json
from genlayer import *

MAX_GATES = 100000
MAX_DEADLINE_MINUTES = 525600
MAX_MINOR = 10**30
UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
HEX = "0123456789abcdefABCDEF"


@gl.evm.contract_interface
class _Wallet:
    class View:
        pass

    class Write:
        pass


def _to_seconds(iso) -> int:
    s = str(iso).strip().replace("Z", "+00:00")
    head = s.split(".")[0].split("+")[0]
    date, _t, clock = head.partition("T")
    y, mo, d = (int(x) for x in date.split("-"))
    hh, mm, ss = (int(x) for x in (clock or "00:00:00").split(":"))
    y2 = y - (1 if mo <= 2 else 0)
    era = (y2 if y2 >= 0 else y2 - 399) // 400
    yoe = y2 - era * 400
    doy = (153 * (mo + (-3 if mo > 2 else 9)) + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return (era * 146097 + doe - 719468) * 86400 + hh * 3600 + mm * 60 + ss


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def _addr_ok(v) -> bool:
    return isinstance(v, str) and len(v) == 42 and v.startswith("0x") and all(c in HEX for c in v[2:]) and v[2:].strip("0") != ""


def _minor(v):
    if not isinstance(v, str):
        return None
    d = v[1:] if v.startswith("-") else v
    if not d.isdigit() or (len(d) > 1 and d[0] == "0") or abs(int(v)) > MAX_MINOR:
        return None
    return int(v)


class CovenantGate(gl.Contract):
    figurelock: Address
    clock: u256
    count: u256
    gates: TreeMap[str, str]
    credits: TreeMap[str, u256]
    escrow: u256

    def __init__(self, figurelock: str):
        if not _addr_ok(figurelock):
            raise gl.vm.UserError("figurelock must be a contract address")
        self.figurelock = Address(figurelock)
        self.clock = u256(_to_seconds(gl.message_raw["datetime"]))
        self.count = u256(0)
        self.escrow = u256(0)

    def _tick(self) -> int:
        now = max(int(self.clock), _to_seconds(gl.message_raw["datetime"]))
        self.clock = u256(now)
        return now

    def _reading(self, reading_id: int) -> dict:
        """FigureLock's compact value, read outside any non-deterministic block."""
        v = gl.get_contract_at(self.figurelock).view().get_value(reading_id)
        if not isinstance(v, dict):
            raise gl.vm.UserError("FigureLock returned no value")
        return v

    def _credit(self, to: str, amount: int) -> None:
        k = to.lower()
        self.credits[k] = u256(int(self.credits.get(k) or 0) + amount)

    def _gate(self, i) -> dict:
        if isinstance(i, bool) or not isinstance(i, int) or str(i) not in self.gates:
            raise gl.vm.UserError("no such gate")
        return json.loads(self.gates[str(i)])

    @gl.public.write.payable
    def open(self, reading_id: int, spec_sha256: str, threshold_minor: str, currency: str, payee: str, deadline_minutes: int) -> dict:
        """Escrow the value sent: the payee is paid if FigureLock reading `reading_id` is OK, an AMOUNT in `currency`,
        read after this gate opened, fresh, and at least `threshold_minor` minor units; otherwise the funder is refunded.
        `spec_sha256` pins the exact field spec the funder agreed to (FigureLock's get_value shows it)."""
        now = self._tick()
        amount = int(gl.message.value or 0)
        if amount <= 0:
            raise gl.vm.UserError("send the escrow with the call")
        th = _minor(threshold_minor)
        if th is None:
            raise gl.vm.UserError("threshold_minor must be a whole number of minor units, as a string")
        if not isinstance(currency, str) or len(currency) != 3 or any(c not in UPPER for c in currency):
            raise gl.vm.UserError("currency must be a three-letter ISO code")
        if not _addr_ok(payee):
            raise gl.vm.UserError("payee must be an address")
        if isinstance(deadline_minutes, bool) or not isinstance(deadline_minutes, int) or not 1 <= deadline_minutes <= MAX_DEADLINE_MINUTES:
            raise gl.vm.UserError(f"deadline_minutes must be 1 to {MAX_DEADLINE_MINUTES}")
        v = self._reading(reading_id)
        if v.get("kind") != "AMOUNT":
            raise gl.vm.UserError("the FigureLock request must be for an AMOUNT")
        if not isinstance(spec_sha256, str) or v.get("spec_sha256") != spec_sha256.lower():
            raise gl.vm.UserError("spec_sha256 does not match the FigureLock request")
        if v.get("status") == "OK" and not v.get("expires_at"):
            raise gl.vm.UserError("this reading is final and never expires: it can never be read after the gate opens")
        readers = v.get("readers") or []
        if readers and payee.lower() not in readers and payee.lower() != v.get("requested_by"):
            raise gl.vm.UserError("the payee cannot read this FigureLock request: name it in readers")
        i = int(self.count)
        if i >= MAX_GATES:
            raise gl.vm.UserError("full")
        self.count = u256(i + 1)
        g = {"id": i, "reading_id": reading_id, "threshold_minor": str(th), "currency": currency, "payee": payee.lower(),
             "funder": gl.message.sender_address.as_hex.lower(), "amount": str(amount), "opened_at": now,
             "spec_sha256": v["spec_sha256"], "url": v.get("url", ""), "requested_by": v.get("requested_by", ""),
             "deadline_at": now + deadline_minutes * 60, "state": "OPEN", "outcome": "", "settled_at": 0, "basis": {}}
        self.gates[str(i)] = _canon(g)
        self.escrow = u256(int(self.escrow) + amount)
        return {"id": i}

    @gl.public.write
    def settle(self, gate_id: int) -> dict:
        now = self._tick()
        g = self._gate(gate_id)
        if g["state"] != "OPEN":
            raise gl.vm.UserError(f"the gate is {g['state']}")
        v = self._reading(g["reading_id"])
        late = now >= g["deadline_at"]
        problem = ""
        if v.get("status") != "OK":
            problem = f"the FigureLock reading is {v.get('status')}"
        elif v.get("kind") != "AMOUNT":
            problem = "the reading is not an AMOUNT"
        elif v.get("currency") != g["currency"]:
            problem = f"the reading is in {v.get('currency')}, not {g['currency']}"
        elif v.get("expires_at") and now >= int(v["expires_at"]):
            problem = "the reading has expired"
        elif int(v.get("read_at") or 0) < g["opened_at"]:
            problem = "the reading was made before the gate opened; read it again"
        elif v.get("spec_sha256") != g["spec_sha256"]:
            problem = "the request's spec changed"
        elif _minor(v.get("minor_units")) is None:
            problem = "the reading's amount is malformed"
        basis = {"status": v.get("status"), "minor_units": v.get("minor_units"), "currency": v.get("currency"),
                 "version": v.get("version"), "read_at": v.get("read_at"), "expires_at": v.get("expires_at")}
        if problem:
            if not late:
                raise gl.vm.UserError(problem + "; settle again later (the funder is refunded after the deadline)")
            outcome, to = "REFUNDED_AT_DEADLINE", g["funder"]
        elif _minor(v["minor_units"]) >= int(g["threshold_minor"]):
            outcome, to = "PAID", g["payee"]
        else:
            outcome, to = "BELOW_THRESHOLD", g["funder"]
        amount = int(g["amount"])
        self._credit(to, amount)
        self.escrow = u256(int(self.escrow) - amount)
        g.update({"state": "SETTLED", "outcome": outcome, "settled_at": now, "basis": basis, "paid_to": to})
        self.gates[str(gate_id)] = _canon(g)
        return {"id": gate_id, "outcome": outcome, "to": to, "amount": str(amount), "reading": basis}

    @gl.public.write
    def withdraw(self) -> dict:
        me = gl.message.sender_address.as_hex
        have = int(self.credits.get(me.lower()) or 0)
        if have <= 0:
            raise gl.vm.UserError("nothing to withdraw")
        self.credits[me.lower()] = u256(0)
        _Wallet(Address(me)).emit_transfer(value=u256(have))
        return {"amount": str(have)}

    @gl.public.view
    def get_gate(self, gate_id: int) -> dict:
        return self._gate(gate_id)

    @gl.public.view
    def credit_of(self, addr: str) -> str:
        return str(int(self.credits.get(str(addr).lower()) or 0))

    @gl.public.view
    def totals(self) -> dict:
        return {"gates": int(self.count), "escrow": str(int(self.escrow)), "figurelock": self.figurelock.as_hex}
