import asyncio, logging, html
from datetime import datetime, timezone

OPEN_THRESHOLD = 5000.0
INCREASE_THRESHOLD = 500.0

class WhaleMonitor:
    def __init__(self, api, db, bot, admin_id, interval=20):
        self.api, self.db, self.bot, self.admin_id, self.interval = api, db, bot, admin_id, interval

    @staticmethod
    def parse_positions(state):
        result = {}
        for item in state.get("assetPositions", []):
            p = item.get("position", {})
            coin = p.get("coin")
            try:
                size = float(p.get("szi", 0))
                value = abs(float(p.get("positionValue", 0)))
                pnl = float(p.get("unrealizedPnl", 0))
            except (TypeError, ValueError):
                continue
            if not coin or size == 0:
                continue
            side = "🟢LONG" if size > 0 else "🔴SHORT"
            lev_data = p.get("leverage") or {}
            lev = None
            if isinstance(lev_data, dict) and lev_data.get("value") is not None:
                lev = f"{lev_data.get('value')}x ({lev_data.get('type','margin')})"
            result[coin] = {"side":side,"size":abs(size),"value":value,"leverage":lev,"pnl":pnl}
        return result

    async def notify(self, address, label, coin, event, pos, value=None, old_value=None):
        value = pos["value"] if value is None else value
        pnl = f"${pos['pnl']:,.2f}" if pos.get("pnl") is not None else "нет данных"
        lev = pos.get("leverage") or "нет данных"
        lines = [
            f"🐳 <b>WHALE AI · {event}</b>",
            f"Монета: <b>{html.escape(coin)}</b>",
            f"Направление: <b>{pos['side']}</b>",
            f"Размер позиции: <b>${value:,.2f}</b>",
        ]
        if old_value is not None:
            lines.append(f"Было: ${old_value:,.2f} → стало: ${pos['value']:,.2f}")
        lines += [f"Плечо: <b>{html.escape(lev)}</b>", f"Нереализованный PnL: <b>{pnl}</b>",
                  f"Кошелёк: <code>{address}</code>", f"Метка: {html.escape(label)}"]
        await self.bot.send_message(self.admin_id, "\n".join(lines), parse_mode="HTML")

    async def process_wallet(self, address, label):
        state = await self.api.clearinghouse_state(address)
        current = self.parse_positions(state)
        previous = self.db.snapshots(address)
        for coin, pos in current.items():
            old = previous.get(coin)
            if old is None:
                if pos["value"] >= OPEN_THRESHOLD:
                    await self.notify(address,label,coin,"ОТКРЫТА",pos)
                    self.db.add_event(address,label,coin,"OPEN",pos["side"],pos["value"],pos["leverage"],str(pos["pnl"]))
            else:
                old_value = float(old["value"])
                if old["side"] != pos["side"]:
                    await self.notify(address,label,coin,"РАЗВОРОТ",pos,old_value=old_value)
                    self.db.add_event(address,label,coin,"REVERSAL",pos["side"],pos["value"],pos["leverage"],str(pos["pnl"]))
                elif pos["value"] - old_value >= INCREASE_THRESHOLD:
                    await self.notify(address,label,coin,"УВЕЛИЧЕНИЕ",pos,old_value=old_value)
                    self.db.add_event(address,label,coin,"INCREASE",pos["side"],pos["value"],pos["leverage"],str(pos["pnl"]))
                # Частичное сокращение не уведомляем, но сохраняем актуальное состояние.
            self.db.save_snapshot(address,coin,pos["side"],pos["size"],pos["value"],pos["leverage"],pos["pnl"])
        for coin, old in previous.items():
            if coin not in current:
                old_pos = {"side":old["side"],"value":float(old["value"]),
                           "leverage":old.get("leverage"),"pnl":old.get("pnl")}
                if old_pos["value"] >= OPEN_THRESHOLD:
                    await self.notify(address,label,coin,"ЗАКРЫТА",old_pos)
                    self.db.add_event(address,label,coin,"CLOSE",old_pos["side"],old_pos["value"],old_pos["leverage"],str(old_pos["pnl"]))
                self.db.delete_snapshot(address,coin)

    async def run(self):
        await self.api.start()
        while True:
            for address,label in self.db.wallets():
                try:
                    await self.process_wallet(address,label)
                except Exception:
                    logging.exception("Ошибка мониторинга кошелька %s", address)
            await asyncio.sleep(self.interval)
