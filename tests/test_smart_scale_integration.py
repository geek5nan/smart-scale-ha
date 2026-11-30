"""Exercise the merged extension against HA Core in an isolated config directory."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

DOMAIN = "smart_scale"


@unittest.skipUnless(importlib.util.find_spec("homeassistant"), "requires Home Assistant Core")
class SmartScaleIntegrationTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from homeassistant import bootstrap, config_entries, loader
        from homeassistant.core import HomeAssistant

        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        components = Path(__file__).resolve().parents[1] / "custom_components"
        (Path(folder.name) / "custom_components").symlink_to(components, target_is_directory=True)
        self.hass = HomeAssistant(folder.name)
        self.hass.config.skip_pip = True
        loader.async_setup(self.hass)
        self.hass.config_entries = config_entries.ConfigEntries(self.hass, {})
        self.assertTrue(await bootstrap.async_load_base_functionality(self.hass))
        self.addAsyncCleanup(self.hass.async_stop, force=True)

    async def add_xiaomi(self, unique_id="xiaomi", **data):
        """A Xiaomi entry with neither source on: just its archive, no Bluetooth or cloud."""
        from types import MappingProxyType
        from homeassistant.config_entries import ConfigEntry
        entry = ConfigEntry(data={"model": "xiaomi", "cloud_enabled": False, "ble_enabled": False, **data},
                            discovery_keys=MappingProxyType({}), domain=DOMAIN, minor_version=1, options=None,
                            source="user", subentries_data=None, title="Xiaomi", unique_id=unique_id, version=1)
        await self.hass.config_entries.async_add(entry)
        await self.hass.async_block_till_done()
        return entry

    async def test_two_xiaomi_entries_keep_separate_history_and_accounts(self):
        from homeassistant.exceptions import ServiceValidationError
        from custom_components.smart_scale.scales.xiaomi_ms3001.instance import suffix
        from custom_components.smart_scale.scales.xiaomi_ms3001.ble_protocol.wire import blob, number
        from custom_components.smart_scale.vendors.xiaomi.account_settings import ACCOUNT
        from custom_components.smart_scale.vendors.xiaomi.session import session_store

        async def call(name, data):
            return await self.hass.services.async_call(DOMAIN, name, data, blocking=True, return_response=True)

        entries = self.hass.config_entries
        stamp = 1700000000000
        with patch("custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup") as collector, patch(
                "homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
            scales = []
            for i, did in enumerate(("1234", "5678")):
                binding = {"device": did, "uid": "10042", "key": "01"*16, "owner": True, "mac": f"02000000000{i+1}"}
                entry = await self.add_xiaomi(unique_id="xiaomi" if not i else "xiaomi:"+did, device_id=did,
                                              binding=binding, ble_enabled=True)
                scales.append(entry)
                ingest = collector.call_args.args[3]
                event = ("lock", blob(30, blob(13, number(1, 600+i))), stamp, stamp)
                await ingest(ble=event)
                await ingest(ble=event)
                await session_store(self.hass, suffix(entry)).async_save(
                    {"uid":"10042", "cookies":"test-cookie", "pass_token":"test-renew", "device_id":"test"})
            first, second = scales
            with self.assertRaises(ServiceValidationError):
                await call(ACCOUNT.logout_action, {})
            async def weighings():
                result = await call("list_measurements", {})
                return {m["id"]:m["weight_kg"] for m in result["measurements"]}
            expected = {f"ms3001{suffix(entry)}:{stamp}":60+i/10 for i, entry in enumerate(scales)}
            self.assertEqual(await weighings(), expected)
            await call(ACCOUNT.logout_action, {"entry_id":first.entry_id})
            self.assertEqual(await weighings(), expected)
            for i, entry in enumerate(scales):
                self.assertTrue(entry.data["ble_enabled"])
                self.assertIn("binding", entry.data)
                state = await call(ACCOUNT.status_action, {"entry_id":entry.entry_id})
                self.assertEqual(state, {"signed_in":bool(i), "account_suffix":"0042" if i else "", "can_renew":bool(i)})
            await entries.async_unload(first.entry_id)
            self.assertTrue((await call(ACCOUNT.status_action, {}))["signed_in"])

    async def test_import_selected_cloud_profiles(self):
        from homeassistant.exceptions import HomeAssistantError
        await self.add_xiaomi()
        async def call(name, data):
            return await self.hass.services.async_call(DOMAIN, name, data, blocking=True, return_response=True)
        people = [{"identity": key, "name":"Test", "sex":"female", "birth_year":1994, "height_cm":168.5}
                  for key in ("42:0", "42:3")]
        async def batch(profiles, provider="example_cloud"):
            result = await call("import_members", {"provider":provider, "members":profiles})
            await self.hass.async_block_till_done()
            return result
        with self.assertRaises(HomeAssistantError):
            await batch([people[0], {**people[1], "height_cm":3}])
        self.assertEqual((await call("list_measurements", {}))["members"], {})
        self.assertEqual(await batch(people), {"created":2,"skipped":0})
        self.assertEqual(await batch([people[0], people[0]]), {"created":0,"skipped":2})
        self.assertEqual(await batch(people[:1], "other_cloud"), {"created":1,"skipped":0})
        result = await call("list_measurements", {})
        self.assertEqual(len(result["members"]),3)
        for profile in result["members"].values():
            self.assertEqual((profile["male"],profile["height_cm"],profile["birth_year"]), (False,168.5,1994))
            self.assertIsNone(profile["reference_weight_kg"])

    async def test_binding_status_does_not_reveal_credential(self):
        from homeassistant.exceptions import HomeAssistantError
        binding = {"device": "1234", "uid": "42", "key": "01"*16, "owner": True, "mac": "020000000001"}
        entry = await self.add_xiaomi(device_id="1234", binding=binding)
        async def read(**options):
            return await self.hass.services.async_call(DOMAIN, "read_bluetooth_binding",
                {"entry_id": entry.entry_id, **options}, blocking=True, return_response=True)
        self.assertEqual(await read(), {"configured": True})
        with self.assertRaises(HomeAssistantError):
            await read(reveal=True)

    async def test_cloud_reference_weight_matches_selected_account(self):
        from custom_components.smart_scale.scales.xiaomi_ms3001 import directory
        from homeassistant.exceptions import HomeAssistantError
        entry = await self.add_xiaomi(device_id="1234")
        members = [{"accountId": 42, "type": 1, "weightTarget": 60},
                   {"accountId": 7, "type": 2, "name": "Sample"}]
        with patch.object(directory, "settings", return_value={"device_id":"1234","cloud_enabled":True}), \
             patch.object(directory, "load_session", AsyncMock(return_value={"uid":"42"})), \
             patch.object(directory.FitnessClient, "fetch", AsyncMock()) as fetch:
            directory.register_directory(self.hass, entry)
            async def read(identity):
                return await self.hass.services.async_call(DOMAIN, directory.ACTION, {"weight_for": identity},
                                                         blocking=True, return_response=True)
            for identity, account in (("42:0", "42"), ("42:7", "7")):
                fetch.side_effect = [members, [{"accountId":account,"weight":72.5}]]
                self.assertEqual(await read(identity), {"weight_kg":72.5})
                fetch.assert_awaited_with("list", {"accountId":account,"page":1,"pageSize":1})
            for rows in ([], [{"accountId":"42","weight":72.5}]):
                fetch.side_effect = [members, rows]
                self.assertIsNone((await read("42:7"))["weight_kg"])
            fetch.side_effect = [members]
            with self.assertRaises(HomeAssistantError):
                await read("99:7")

    async def test_diagnostics_leave_out_keys_addresses_and_readings(self):
        from custom_components.smart_scale.core import measurements, timeline
        from custom_components.smart_scale.diagnostics import async_get_config_entry_diagnostics
        binding = {"device": "1234", "uid": "123", "key": "01" * 16, "owner": True, "mac": "020000000001"}
        entry = await self.add_xiaomi(device_id="1234", binding=binding, member_directory_snapshot=[{"name": "PrivateDirectoryName"}])
        await self.hass.async_block_till_done()
        [household] = self.households()
        member = (await self.hass.services.async_call(DOMAIN, "add_member", {
            "name": "Quinn Example", "sex": "female", "birth_year": 1991, "height_cm": 163.5},
            blocking=True, return_response=True))["member_id"]
        await self.hass.async_block_till_done()
        # Distinctive readings from two scales: none may appear in any export.
        store = await measurements.async_get(self.hass)
        await store.async_add({"scale": "afu:02:00:00:00:00:07", "measured_at": "2026-03-04T05:06:07+00:00",
                               "weight_kg": 81.37, "impedance": [432.1, 398.7], "person": member, "quality": "ok"})
        self.addCleanup(timeline.register(self.hass, "ms3001", lambda people: [{
            "id": "ms3001:1", "source": "ms3001", "measured_at": "2026-02-03T04:05:06+08:00", "weight_kg": 64.29,
            "person": None, "pending": True, "quality": None, "metrics": {"weight": 64.29, "body_fat": 27.61}}]))
        for exported in (entry, household):
            report = await async_get_config_entry_diagnostics(self.hass, exported)
            text = repr(report)
            for secret in ("01" * 16, "020000000001", "1234", "PrivateDirectoryName", "Quinn", member, "81.37", "432.1", "64.29", "27.61",
                           "2026-03-04", "05:06:07", "2026-02-03", "02:00:00:00:00:07"):
                self.assertNotIn(secret, text, exported.title)
            self.assertEqual(report["weighings"]["afu"]["assigned"], 1)
            self.assertEqual(report["weighings"]["ms3001"]["pending"], 1)
        self.assertEqual((await async_get_config_entry_diagnostics(self.hass, entry))["model"], "xiaomi")

    async def test_turning_mi_fitness_off_forgets_the_sign_in(self):
        from homeassistant.helpers.storage import Store
        from custom_components.smart_scale.scales.xiaomi_ms3001 import flow as config_flow
        from custom_components.smart_scale.scales.xiaomi_ms3001.binding import load_binding
        hass, entries = self.hass, self.hass.config_entries
        binding = {"device": "1234", "uid": "123", "key": "01" * 16, "owner": True, "mac": "020000000001"}
        session = Store(hass, 1, "ms3001_reconcile.session")
        await session.async_save({"uid": "123", "cookies": "synthetic", "ssecurity": "synthetic", "members": []})
        with patch("custom_components.smart_scale.scales.xiaomi_ms3001.reconcile.setup", AsyncMock()), patch(
            "custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup"
        ), patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
            entry = await self.add_xiaomi(device_id="1234", binding=binding, cloud_enabled=True, ble_enabled=True)
            await entries.async_reload(entry.entry_id)          # an ordinary reload keeps it
            await hass.async_block_till_done()
            self.assertIsNotNone(await session.async_load())
            flow = await entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
            await entries.flow.async_configure(flow["flow_id"], {"next_step_id": "sources"})
            with patch.object(config_flow, "list_bound_scales", AsyncMock(side_effect=AssertionError)):
                done = await entries.flow.async_configure(flow["flow_id"], {
                    "ble_enabled": True, "cloud_enabled": False, "upload_to_mi_fitness": False})
            await hass.async_block_till_done()
            self.assertEqual(done["reason"], "reconfigure_successful")
            self.assertIsNone(await session.async_load())
            self.assertEqual(load_binding(hass, dict(entry.data))[1], bytes.fromhex("01" * 16))  # Bluetooth still works
            # Removing the entry forgets a sign-in saved since.
            await session.async_save({"uid": "123", "cookies": "synthetic", "ssecurity": "synthetic", "members": []})
            await entries.async_remove(entry.entry_id)
            await hass.async_block_till_done()
            self.assertIsNone(await session.async_load())

    async def test_member_list_reads_with_a_sign_in_saved_without_members(self):
        """A sign-in saved while fetching the binding has no imported member mapping; reading still works."""
        from homeassistant.helpers.storage import Store
        from custom_components.smart_scale.vendors.xiaomi.session import FitnessClient
        hass = self.hass
        binding = {"device": "1234", "uid": "123", "key": "01" * 16, "owner": True, "mac": "020000000001"}
        await Store(hass, 1, "ms3001_reconcile.session").async_save({"uid": "123", "cookies": "synthetic", "ssecurity": "synthetic"})
        rows = [{"accountId": 123, "type": 1}, {"accountId": 45, "type": 2, "name": "Rowan"}]
        with patch.object(FitnessClient, "fetch", AsyncMock(return_value=rows)), patch(
            "custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup"
        ), patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
            entry = await self.add_xiaomi(device_id="1234", binding=binding, cloud_enabled=True, ble_enabled=True)
            await hass.async_block_till_done()
            reply = await hass.services.async_call(DOMAIN, "list_virtual_members", {"entry_id": entry.entry_id},
                                                   blocking=True, return_response=True)
            self.assertEqual([m["current_name"] for m in reply["members"]], ["Rowan"])
            await hass.config_entries.async_unload(entry.entry_id)

    def frontend(self):
        """Pretend the frontend is loaded and the panel is built; returns the panel registration mock."""
        from unittest.mock import MagicMock
        self.hass.config.components.add("frontend")
        self.hass.http = MagicMock(async_register_static_paths=AsyncMock())
        register = AsyncMock()
        for p in (patch("homeassistant.components.panel_custom.async_register_panel", register),
                  patch("custom_components.smart_scale.household.panel_version", return_value="test"),
                  patch("homeassistant.components.frontend.async_remove_panel", return_value=None)):
            self.enterContext(p)
        return register

    def households(self):
        return [e for e in self.hass.config_entries.async_entries(DOMAIN) if e.data.get("model") == "household"]

    async def test_xiaomi_alone_brings_up_the_household(self):
        """Only a Xiaomi scale configured: members can still be added and the panel opens."""
        from homeassistant.config_entries import ConfigEntryState
        register = self.frontend()
        await self.add_xiaomi()
        await self.hass.async_block_till_done()
        [household] = self.households()
        self.assertEqual(household.state, ConfigEntryState.LOADED)
        self.assertTrue(self.hass.services.has_service(DOMAIN, "add_member"))
        self.assertEqual(register.await_count, 1)
        reply = await self.hass.services.async_call(DOMAIN, "add_member", {
            "name": "Sam", "sex": "female", "birth_year": 1992, "height_cm": 165}, blocking=True, return_response=True)
        self.assertTrue(reply["member_id"])

    async def test_scales_setting_up_together_share_one_household(self):
        import asyncio
        from types import MappingProxyType
        from homeassistant.config_entries import ConfigEntry, ConfigEntryState
        register = self.frontend()
        afu = ConfigEntry(data={"model": "afu", "addresses": ["02:00:00:00:00:01"]}, discovery_keys=MappingProxyType({}),
                          domain=DOMAIN, minor_version=1, options=None, source="bluetooth", subentries_data=None,
                          title="AFU", unique_id="afu", version=1)
        with patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)), patch(
            "homeassistant.components.bluetooth.async_register_callback", return_value=lambda: None
        ), patch("homeassistant.components.bluetooth.async_register_advertisement_callback", return_value=lambda: None):
            await asyncio.gather(self.add_xiaomi(), self.hass.config_entries.async_add(afu))
            await self.hass.async_block_till_done()
            [household] = self.households()
            self.assertEqual(household.state, ConfigEntryState.LOADED)
            self.assertEqual(register.await_count, 1)
            # Removing one brand leaves the household and the other brand working.
            xiaomi = next(e for e in self.hass.config_entries.async_entries(DOMAIN) if e.data.get("model") == "xiaomi")
            await self.hass.config_entries.async_remove(xiaomi.entry_id)
            await self.hass.async_block_till_done()
            self.assertEqual((household.state, afu.state), (ConfigEntryState.LOADED, ConfigEntryState.LOADED))
            self.assertTrue(self.hass.services.has_service(DOMAIN, "add_member"))
            await self.hass.config_entries.async_reload(afu.entry_id)
            await self.hass.async_block_till_done()
            self.assertEqual(len(self.households()), 1)

    async def test_restored_history_is_silent(self):
        """Old weighings never fire the Weighed event, whichever source loads first; new ones fire once."""
        from unittest.mock import MagicMock
        from custom_components.smart_scale.core import timeline
        from custom_components.smart_scale.household import Announcer

        hass = self.hass
        people = MagicMock(get=lambda pid: {"name": pid.title()} if pid else None)
        records = {"early": [], "late": []}

        def weighing(wid, person):
            return {"id": wid, "person": person, "measured_at": "2026-01-02T08:00:00+00:00", "source": "test",
                    "weight_kg": 70.0, "metrics": {"weight": 70.0, "body_fat": 20.0}}

        events = []
        hass.bus.async_listen("smart_scale_weighing", lambda event: events.append(event.data["weighing_id"]))

        async def run(order):
            for name in records:
                records[name] = [weighing(f"{name}:old", "sam")]
            entry = MagicMock(entry_id="household")
            removers = []
            if order == "sources first":
                removers += [timeline.register(hass, name, lambda p, n=name: list(records[n])) for name in records]
                announcer = Announcer(hass, entry, people)
            else:
                removers.append(timeline.register(hass, "early", lambda p: list(records["early"])))
                announcer = Announcer(hass, entry, people)
                removers.append(timeline.register(hass, "late", lambda p: list(records["late"])))  # loads after the household
            async_dispatcher_send(hass, timeline.SIGNAL)
            await hass.async_block_till_done()
            self.assertEqual(events, [], order)

            records["late"].append(weighing("late:new", "sam"))          # measured now
            records["early"].append(weighing("early:pending", None))     # nobody recognised
            async_dispatcher_send(hass, timeline.SIGNAL)
            await hass.async_block_till_done()
            self.assertEqual(events, ["late:new"], order)

            records["early"][-1]["person"] = "sam"                       # an owner appears indirectly (a new link)
            async_dispatcher_send(hass, timeline.SIGNAL)
            await hass.async_block_till_done()
            self.assertEqual(events, ["late:new"], order)

            announcer.expect("early:old")                                # reassigned through assign_measurement
            records["early"][0]["person"] = "kim"
            async_dispatcher_send(hass, timeline.SIGNAL)
            await hass.async_block_till_done()
            self.assertEqual(events, ["late:new", "early:old"], order)
            for remove in removers:
                remove()
            for unload in [c.args[0] for c in entry.async_on_unload.call_args_list]:
                unload()
            events.clear()

        from homeassistant.helpers.dispatcher import async_dispatcher_send
        await run("sources first")
        await run("household first")

    async def test_weighed_device_trigger_passes_the_event(self):
        from homeassistant.helpers import device_registry as dr
        from custom_components.smart_scale.device_trigger import async_attach_trigger, async_get_triggers
        await self.add_xiaomi()
        await self.hass.async_block_till_done()
        [household] = self.households()
        reply = await self.hass.services.async_call(DOMAIN, "add_member", {
            "name": "Sam", "sex": "female", "birth_year": 1992, "height_cm": 165}, blocking=True, return_response=True)
        await self.hass.async_block_till_done()
        [household] = self.households()
        device = dr.async_get(self.hass).async_get_device_by_identifier((DOMAIN, f"member_{reply['member_id']}"), household.entry_id)
        [config] = await async_get_triggers(self.hass, device.id)
        fired = []
        remove = await async_attach_trigger(self.hass, config, lambda variables, context=None: fired.append(variables),
                                            {"trigger_data": {}, "domain": "automation", "name": "t", "home_assistant_start": False,
                                             "variables": {}})
        self.hass.bus.async_fire("smart_scale_weighing", {"device_id": "someone else", "weight_kg": 1})
        self.hass.bus.async_fire("smart_scale_weighing", {"device_id": device.id, "weight_kg": 61.5})
        await self.hass.async_block_till_done()
        remove()
        self.assertEqual([v["trigger"]["event"].data["weight_kg"] for v in fired], [61.5])

    async def test_concurrent_setups_share_one_measurement_store(self):
        """Scale and household entries load at the same time; both must get the same store."""
        import asyncio
        from custom_components.smart_scale.core import measurements

        first, second = await asyncio.gather(measurements.async_get(self.hass), measurements.async_get(self.hass))
        self.assertIs(first, second)
        self.assertIs(self.hass.data[DOMAIN]["measurements"], first)
        await first.async_add({"scale": "afu:x", "measured_at": "2026-11-28T13:24:17+00:00", "weight_kg": 70.0})
        self.assertEqual(len((await measurements.async_get(self.hass)).records), 1)

    async def test_local_cloud_toggle_and_reload(self):
        from homeassistant.config_entries import ConfigEntryState
        from homeassistant.helpers.storage import Store
        from custom_components.smart_scale.scales.xiaomi_ms3001 import reconcile

        from custom_components.smart_scale.scales.xiaomi_ms3001 import flow as config_flow

        hass = self.hass
        entries = hass.config_entries
        with patch.object(reconcile, "load_session", AsyncMock(side_effect=AssertionError)):
            entry = await self.add_xiaomi()
        self.assertEqual(entry.state, ConfigEntryState.LOADED)
        self.assertIsNotNone(hass.states.get("sensor.ms3001_weight"))
        self.assertFalse(hass.services.has_service(DOMAIN, "sync_mi_fitness"))
        # A weighing already in the archive survives reloads and the Mi Fitness switch.
        await Store(hass, 1, "ms3001_history.archive").async_save({"profiles": {"unassigned": "Pending"}, "records": {
            "1100000000000": {"row": {"time": "2004-11-09T19:06:40+08:00", "weight": 70.0,
                                      "person": "unassigned", "name": "Pending"}, "detail": {}}}})
        await entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        self.assertEqual(hass.states.get("sensor.ms3001_weight").state, "70.0")
        await Store(hass, 1, "ms3001_reconcile.session").async_save(
            {"uid": "fixture", "cookies": "fixture", "ssecurity": "fixture", "members": []}
        )
        item = {"device": "999", "uid": "123", "key": "01" * 16, "owner": True, "mac": "020000000001"}
        for enabled in (True, False):
            flow = await entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
            fid = flow["flow_id"]
            self.assertEqual(flow["type"], "menu")
            await entries.flow.async_configure(fid, {"next_step_id": "sources"})
            none = await entries.flow.async_configure(fid, {"ble_enabled": False, "cloud_enabled": False,
                                                           "upload_to_mi_fitness": True})
            self.assertEqual(none["errors"], {"base": "no_source"})
            with patch.object(config_flow, "list_bound_scales", AsyncMock(return_value={"999": item})) as lookup, patch(
                "custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup"
            ), patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
                # Mi Fitness on with no scale chosen yet: the saved sign-in finds it, and the only one is taken.
                result = await entries.flow.async_configure(fid, {"ble_enabled": not enabled, "cloud_enabled": enabled,
                                                                 "upload_to_mi_fitness": True})
                self.assertEqual(result["reason"], "reconfigure_successful")
                self.assertEqual(lookup.called, enabled)
                await hass.async_block_till_done()
            self.assertEqual(entry.state, ConfigEntryState.LOADED)
            self.assertEqual(hass.services.has_service(DOMAIN, "sync_mi_fitness"), enabled)
            self.assertEqual(hass.states.get("sensor.ms3001_weight").state, "70.0")
            # Uploading needs Mi Fitness, and only covers weighings from when it was switched on.
            self.assertEqual((entry.data["upload_to_mi_fitness"], bool(entry.data["upload_since"])), (enabled, enabled))
            self.assertEqual(hass.services.has_service(DOMAIN, "upload_weighing"), enabled)
        await entries.async_unload(entry.entry_id)

    async def test_afu_member_weighing_and_reassign(self):
        from types import SimpleNamespace
        from homeassistant.helpers import entity_registry as er
        from homeassistant.util import dt
        from datetime import date
        from homeassistant.config_entries import ConfigEntryState
        from custom_components.smart_scale.scales.afu_fg2508wb.session import UNKNOWN, Weighing

        hass, entries = self.hass, self.hass.config_entries
        info = SimpleNamespace(name="AFU-WL-TZ-A1", address="02:00:00:00:00:01")
        with patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)), patch(
            "homeassistant.components.bluetooth.async_register_callback", return_value=lambda: None
        ), patch("homeassistant.components.bluetooth.async_register_advertisement_callback", return_value=lambda: None):
            form = await entries.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
            entry = (await entries.flow.async_configure(form["flow_id"], {}))["result"]
            await hass.async_block_till_done()
            household = next(e for e in entries.async_entries(DOMAIN) if e.data.get("model") == "household")
            self.assertEqual(household.state, ConfigEntryState.LOADED)
            from homeassistant.exceptions import HomeAssistantError
            from homeassistant.helpers import device_registry as dr
            devices = dr.async_get(hass)

            async def member_action(action, data, response=False):
                result = await hass.services.async_call(DOMAIN, action, data, blocking=True, return_response=response)
                await hass.async_block_till_done()
                return result
            member = {"sex": "male", "birth_year": 1984, "birth_month": 3, "height_cm": 172, "reference_weight_kg": 78}
            with self.assertRaises(HomeAssistantError):
                await member_action("add_member", member | {"name": "Alex", "birth_year": date.today().year})
            member_id = (await member_action("add_member", member | {"name": "Alex"}, True))["member_id"]

            # Each member is a device of the household entry: a name and a link to the panel, no entities.
            registry = er.async_get(hass)
            device = devices.async_get_device_by_identifier((DOMAIN, f"member_{member_id}"), household.entry_id)
            self.assertEqual((device.name, device.model, device.configuration_url),
                             ("Alex", "Household member", "homeassistant://smart-scale"))
            self.assertEqual(er.async_entries_for_config_entry(registry, household.entry_id), [])
            from custom_components.smart_scale.device_trigger import async_get_triggers
            self.assertEqual([t["type"] for t in await async_get_triggers(hass, device.id)], ["weighed"])
            events = []
            hass.bus.async_listen("smart_scale_weighing", lambda event: events.append(event.data))
            scale = next(iter(entry.runtime_data.values()))  # its one scale
            profile, found = scale.choose(78.4)
            self.assertEqual((profile.height_cm, profile.male, found.person), (172, True, member_id))
            await scale.on_done(Weighing(78.4, dt.utcnow().isoformat(), 100, [520, 470]), found)
            await hass.async_block_till_done()
            # Each weighing given to a member is announced once, for automations ("Weighed" on the device).
            self.assertEqual([(e["device_id"], e["name"], e["source"], e["weight_kg"]) for e in events],
                             [(device.id, "Alex", "afu", 78.4)])
            self.assertAlmostEqual(events[0]["metrics"]["body_fat"], 29.0, delta=0.3)
            listing = await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True,
                                                     return_response=True)
            record = listing["measurements"][-1]
            self.assertEqual((record["person_name"], record["quality"]), ("Alex", "ok"))
            self.assertEqual(scale.choose(60)[0], UNKNOWN)

            await member_action("update_member", member | {"member_id": member_id, "name": "Alex W", "height_cm": 173})
            self.assertEqual(devices.async_get(device.id).name, "Alex W")
            self.assertEqual(scale.choose(78.4)[0].height_cm, 173)

            from custom_components.smart_scale import async_remove_config_entry_device
            stale = devices.async_get_or_create(config_entry_id=entry.entry_id, identifiers={(DOMAIN, "person_gone")})
            self.assertTrue(await async_remove_config_entry_device(hass, entry, stale))
            # A member's device is removed with the member, in the panel, not on the device page.
            self.assertFalse(await async_remove_config_entry_device(hass, household, devices.async_get(device.id)))

            await hass.services.async_call(DOMAIN, "assign_measurement", {"measurement_id": record["id"]},
                                           blocking=True)
            await hass.async_block_till_done()
            self.assertEqual(len(events), 1)  # unassigning is not a weighing for anyone
            await hass.services.async_call(DOMAIN, "assign_measurement",
                                           {"measurement_id": record["id"], "person_id": member_id}, blocking=True)
            await member_action("remove_member", {"member_id": member_id})
            pending = await hass.services.async_call(DOMAIN, "list_measurements", {"pending_only": True},
                                                     blocking=True, return_response=True)
            self.assertEqual([m["id"] for m in pending["measurements"]], [record["id"]])
            self.assertIsNone(devices.async_get(device.id))  # the device went with the member

            kid = (await member_action("add_member", {"name": "Kid", "sex": "female", "birth_year": 2018,
                                                      "height_cm": 120}, True))["member_id"]
            listing = await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True, return_response=True)
            self.assertEqual((listing["members"][kid]["name"], listing["members"][kid]["birth_month"]), ("Kid", None))
            with self.assertRaises(HomeAssistantError):
                await member_action("update_member", {"member_id": kid, "name": "Kid", "sex": "female",
                                                      "birth_year": date.today().year, "height_cm": 120})
            await member_action("update_member", {"member_id": kid, "name": "Kiddo", "sex": "female", "birth_year": 2018,
                                                  "birth_month": 5, "height_cm": 121})
            listing = await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True, return_response=True)
            self.assertEqual((listing["members"][kid]["name"], listing["members"][kid]["birth_month"]), ("Kiddo", 5))
            await member_action("remove_member", {"member_id": kid})
            self.assertNotIn(kid, (await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True,
                                                                  return_response=True))["members"])
            await entries.async_unload(entry.entry_id)
            await entries.async_unload(household.entry_id)
            self.assertFalse(hass.services.has_service(DOMAIN, "assign_measurement"))

    async def test_afu_discovery_alongside_xiaomi(self):
        from types import SimpleNamespace
        from homeassistant.config_entries import ConfigEntryState
        from homeassistant.helpers import entity_registry as er

        entries = self.hass.config_entries
        mi = await self.add_xiaomi()
        info = SimpleNamespace(name="AFU-WL-TZ-A1", address="02:00:00:00:00:01")
        with patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)), patch(
            "homeassistant.components.bluetooth.async_register_callback", return_value=lambda: None
        ), patch("homeassistant.components.bluetooth.async_register_advertisement_callback", return_value=lambda: None):
            form = await entries.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
            self.assertEqual(form["step_id"], "afu_confirm")
            result = await entries.flow.async_configure(form["flow_id"], {})
            await self.hass.async_block_till_done()
            afu = result["result"]
            self.assertEqual(afu.state, ConfigEntryState.LOADED)
            self.assertEqual(mi.state, ConfigEntryState.LOADED)
            sensors = er.async_entries_for_config_entry(er.async_get(self.hass), afu.entry_id)
            self.assertEqual({item.unique_id for item in sensors},
                             {f"afu_{info.address}_{key}" for key in ("weight", "battery", "rssi", "online")})
            repeat = await entries.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
            self.assertEqual(repeat["reason"], "already_configured")
            # The brand entry gathers its scales: a second one becomes another device under it.
            self.assertEqual((afu.title, afu.data["addresses"]), ("AFU × Welland", [info.address]))
            second = SimpleNamespace(name="AFU-WL-TZ-A1", address="02:00:00:00:00:02")
            form = await entries.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=second)
            added = await entries.flow.async_configure(form["flow_id"], {})
            self.assertEqual(added["reason"], "afu_added")
            await self.hass.async_block_till_done()
            afu = entries.async_get_entry(afu.entry_id)
            self.assertEqual(sorted(afu.runtime_data), [info.address, second.address])
            self.assertEqual(len([e for e in entries.async_entries(DOMAIN) if e.data.get("model") == "afu"]), 1)
            from homeassistant.helpers import device_registry as dr
            scales = dr.async_entries_for_config_entry(dr.async_get(self.hass), afu.entry_id)
            self.assertEqual(sorted(d.name for d in scales), ["AFU scale 00:01", "AFU scale 00:02"])
            # Deleting a scale's device removes the scale.
            from custom_components.smart_scale import async_remove_config_entry_device
            gone = next(d for d in scales if d.name == "AFU scale 00:02")
            self.assertTrue(await async_remove_config_entry_device(self.hass, afu, gone))
            await self.hass.async_block_till_done()
            afu = entries.async_get_entry(afu.entry_id)
            self.assertEqual((afu.data["addresses"], list(afu.runtime_data)), ([info.address], [info.address]))
            await entries.async_unload(afu.entry_id)
            self.assertIsNotNone(self.hass.states.get("sensor.ms3001_weight"))

    async def test_ms3001_joins_household(self):
        """MS3001 weighings reach members linked to the scale's own identity; without Mi Fitness HA assigns
        pending ones and computes their composition, with Mi Fitness they are claimed there."""
        from types import SimpleNamespace
        from homeassistant.core import SupportsResponse
        from homeassistant.exceptions import HomeAssistantError
        from homeassistant.helpers import device_registry as dr, entity_registry as er
        from homeassistant.helpers.dispatcher import async_dispatcher_send
        from homeassistant.util import dt
        from custom_components.smart_scale.scales.afu_fg2508wb.session import Weighing

        hass, entries = self.hass, self.hass.config_entries
        mi = await self.add_xiaomi()
        self.assertEqual(mi.title, "Xiaomi")  # the brand; the MS3001 is its device
        info = SimpleNamespace(name="AFU-WL-TZ-A1", address="02:00:00:00:00:01")
        with patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)), patch(
            "homeassistant.components.bluetooth.async_register_callback", return_value=lambda: None
        ), patch("homeassistant.components.bluetooth.async_register_advertisement_callback", return_value=lambda: None):
            form = await entries.flow.async_init(DOMAIN, context={"source": "bluetooth"}, data=info)
            afu = (await entries.flow.async_configure(form["flow_id"], {}))["result"]
            await hass.async_block_till_done()

            # The MS3001 is a device with its latest weight; weighings themselves live in the panel.
            registry = er.async_get(hass)
            weight_entity = registry.async_get_entity_id("sensor", DOMAIN, "ms3001_weight")
            device = dr.async_get(hass).async_get(registry.async_get(weight_entity).device_id)
            self.assertEqual((device.name, device.model), ("Xiaomi 8-Electrode Body Composition Scale", "XMTZC01YM"))
            self.assertEqual(hass.states.get(weight_entity).name, "Xiaomi 8-Electrode Body Composition Scale Weight")
            # Without Bluetooth direct read there is nothing to say about the radio.
            self.assertEqual({e.unique_id for e in er.async_entries_for_config_entry(registry, mi.entry_id)},
                             {"ms3001_weight"})

            runtime = hass.data["ms3001_history"]
            now = dt.now()
            earlier = int((now.timestamp() - 3600) * 1000)
            later = int((now.timestamp() - 60) * 1000)

            impedances = [13000, 11780, 11880, 11980, 12080, 9900, 11368, 10343, 10427, 10511, 10595, 8764]

            def row(ms, person, name, weight, fat, extra):
                time = dt.as_local(dt.utc_from_timestamp(ms / 1000)).isoformat()
                return {"row": {"time": time, "weight": weight, "person": person, "name": name, "fat": fat},
                        "detail": {"Report": {"weight": weight, "body_fat_rate": fat, "bmi": 26.7,
                                              "muscle_mass": 56.3, "visceral_fat": 9, "bpm": 72}, **extra}}
            runtime["archive"]["profiles"].update({"mi_alex": "Alex (Mi)", "unassigned": "Pending"})
            runtime["archive"]["records"].update({
                # The scale attributed this one to the holder of Xiaomi account 123.
                str(earlier): row(earlier, "mi_alex", "Alex (Mi)", 79.1, 24.6,
                                  {"NativeReport": {"userId": 123, "accountId": 123}}),
                # Nobody was identified; the impedances still came through.
                str(later): row(later, "unassigned", "Pending", 61.3, 28.4, {}),
            })
            runtime["archive"]["records"][str(later)]["detail"]["Report"].update(
                {f"{band}{pair}": value for (band, pair), value in zip(
                    [(b, p) for b in ("lfz", "hfz") for p in ("12", "13", "14", "23", "24", "34")], impedances)})
            runtime["owner_uid"] = "123"
            hass.data["ms3001_reconcile"] = {"directory": [{"id": "mi_alex", "name": "Alex (Mi)", "account_ids": ["123"]}]}
            from custom_components.smart_scale.scales.xiaomi_ms3001.model import views
            runtime["views"] = views(runtime["archive"])
            async_dispatcher_send(hass, "ms3001_history")
            await hass.async_block_till_done()
            self.assertEqual(hass.states.get(weight_entity).state, "61.3")

            async def reminder_listing():
                return await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True,
                                                      return_response=True)

            before = await reminder_listing()
            for dismissed in (True, True, False):
                await hass.services.async_call(DOMAIN, "dismiss_identity",
                                               {"identity": "123:0", "dismissed": dismissed}, blocking=True)
                after = await reminder_listing()
                self.assertEqual(after["measurements"], before["measurements"])
                self.assertEqual(after["dismissed_identities"], ["123:0"] if dismissed else [])
                from custom_components.smart_scale.core.measurements import Measurements
                reloaded = Measurements(hass)
                await reloaded.async_load()
                self.assertEqual(reloaded.dismissed_identities, set(after["dismissed_identities"]))


            added = await hass.services.async_call(DOMAIN, "add_member", {
                "name": "Alex", "sex": "male", "birth_year": 1986, "height_cm": 172, "reference_weight_kg": 70,
                "ms3001_person": "123:0"}, blocking=True, return_response=True)
            await hass.async_block_till_done()
            alex = added["member_id"]
            with self.assertRaises(HomeAssistantError):  # one scale member, one household member
                await hass.services.async_call(DOMAIN, "add_member", {
                    "name": "Other", "sex": "male", "birth_year": 1979, "height_cm": 165,
                    "ms3001_person": "123:0"}, blocking=True)

            listing = await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True,
                                                     return_response=True)
            expected_scales = [d for e in (mi, afu) for d in dr.async_entries_for_config_entry(dr.async_get(hass), e.entry_id)]
            self.assertEqual({s["id"] for s in listing["scales"]}, {d.id for d in expected_scales})
            scales = {s["id"]: s for s in listing["scales"]}
            self.assertEqual((scales[device.id]["name"], scales[device.id]["entry_id"], scales[device.id]["reconfigurable"]),
                             (device.name, mi.entry_id, True))
            afu_scale = next(s for s in listing["scales"] if s["entry_id"] == afu.entry_id)
            # The panel reads each scale's state from these entities; the AFU has no settings to change.
            self.assertFalse(afu_scale["reconfigurable"])
            self.assertEqual(set(afu_scale["status"]), {"connected", "battery"})
            self.assertTrue(all(hass.states.get(e) for e in afu_scale["status"].values()))
            source = listing["sources"]["ms3001"]
            self.assertEqual((source["ble_enabled"], source["cloud"]["reauth"]), (bool(mi.data.get("ble_enabled")), False))
            mine, pending = listing["measurements"]
            self.assertEqual((mine["source"], mine["person"], mine["metrics"]["body_fat"], mine["metrics"]["heart_rate"]),
                             ("ms3001", alex, 24.6, 72))
            self.assertEqual((pending["pending"], pending["metrics"]), (True, {"weight": 61.3}))
            self.assertEqual(listing["sources"]["ms3001"]["link_choices"], {"123:0": "Alex (Mi)"})
            self.assertFalse(listing["sources"]["ms3001"]["claim"])

            events = []
            hass.bus.async_listen("smart_scale_weighing", lambda event: events.append(event.data))
            # The MS3001 weighing, not the old entered weight, is the reference on the AFU.
            afu_scale = next(iter(afu.runtime_data.values()))
            self.assertEqual(afu_scale.choose(78.2)[1].person, alex)
            await afu_scale.on_done(Weighing(78.6, dt.utcnow().isoformat(), 100, [516, 466]),
                                    afu_scale.choose(78.6)[1])
            await hass.async_block_till_done()
            self.assertEqual([(e["person_id"], e["source"]) for e in events], [(alex, "afu")])

            async def details(weighing_id):
                return (await hass.services.async_call(DOMAIN, "get_measurement", {"measurement_id": weighing_id},
                                                       blocking=True, return_response=True))["details"]
            self.assertEqual({k: v for k, v in (await details(mine["id"]))["parameters"].items() if k in ("muscle_mass", "bpm")},
                             {"muscle_mass": 56.3, "bpm": 72})
            latest = (await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True,
                                                     return_response=True))["measurements"][-1]
            afu_details = await details(latest["id"])
            self.assertEqual((afu_details["impedance"], afu_details["match"]["reason"]), ([516, 466], "matched"))

            # Ignoring hides a pending weighing (any scale) from the pending list, and can be undone.
            async def pending_ids():
                found = await hass.services.async_call(DOMAIN, "list_measurements", {"pending_only": True},
                                                       blocking=True, return_response=True)
                return [m["id"] for m in found["measurements"]]
            self.assertEqual(await pending_ids(), [pending["id"]])
            await hass.services.async_call(DOMAIN, "ignore_measurement", {"measurement_id": pending["id"]}, blocking=True)
            self.assertEqual(await pending_ids(), [])
            await hass.services.async_call(DOMAIN, "ignore_measurement",
                                           {"measurement_id": pending["id"], "ignored": False}, blocking=True)
            self.assertEqual(await pending_ids(), [pending["id"]])
            with self.assertRaises(HomeAssistantError):  # only pending weighings can be ignored
                await hass.services.async_call(DOMAIN, "ignore_measurement", {"measurement_id": mine["id"]}, blocking=True)
            await hass.services.async_call(DOMAIN, "ignore_measurement", {"measurement_id": pending["id"]}, blocking=True)

            # Without Mi Fitness, HA assigns it and computes Alex's composition from the impedances.
            self.assertTrue(pending["reassignable"])
            await hass.services.async_call(DOMAIN, "assign_measurement", {
                "measurement_id": pending["id"], "person_id": alex}, blocking=True)
            mine_now = next(m for m in (await hass.services.async_call(
                DOMAIN, "list_measurements", {}, blocking=True, return_response=True))["measurements"] if m["id"] == pending["id"])
            self.assertEqual((mine_now["person"], mine_now["pending"], mine_now["metrics"]["method"]), (alex, False, "v432"))
            self.assertGreater(mine_now["metrics"]["body_fat"], 0)
            computed = await details(pending["id"])
            self.assertEqual((computed["report_source"], computed["parameters"]["lfz12"]), ("v432", 13000))
            self.assertIn("left_upper_limb_muscle_mass", computed["parameters"])
            await hass.services.async_call(DOMAIN, "assign_measurement", {"measurement_id": pending["id"]}, blocking=True)
            self.assertEqual(await pending_ids(), [pending["id"]])  # undone: pending again

            # With Mi Fitness, HA still decides: the weighing is Alex's at once, and is claimed in Mi Fitness
            # for the linked Mi Fitness member in the background.
            calls, failing = [], []

            async def list_claims(call):
                return {"rows": [{"id": "c1", "measured_ms": later + 800, "weight": 61.3}], "unfinished": [], "members": []}

            async def claim_member(call):
                if failing:
                    raise HomeAssistantError("Mi Fitness cannot tell")
                calls.append(dict(call.data))
                return {"status": "confirmed"}

            async def owner(weighing_id):
                found = await hass.services.async_call(DOMAIN, "list_measurements", {}, blocking=True, return_response=True)
                m = next(m for m in found["measurements"] if m["id"] == weighing_id)
                return m["person"], m["pending"]

            import voluptuous as vol
            from custom_components.smart_scale.core.entry_actions import register
            register(hass, mi, "list_claims", list_claims, supports_response=SupportsResponse.ONLY)
            register(hass, mi, "claim_member", claim_member, schema=vol.Schema({}, extra=vol.ALLOW_EXTRA), supports_response=SupportsResponse.OPTIONAL)
            await hass.services.async_call(DOMAIN, "assign_measurement", {
                "measurement_id": pending["id"], "person_id": alex}, blocking=True)
            self.assertEqual(await owner(pending["id"]), (alex, False))
            await hass.async_block_till_done(wait_background_tasks=True)
            self.assertEqual(calls, [{"entry_id": mi.entry_id, "measured_ms": later + 800, "claim_id": "c1", "person_id": "mi_alex", "weight": 61.3}])

            # Mi Fitness failing to take it never leaves the weighing stuck: it stays Alex's, with a notice.
            await hass.services.async_call(DOMAIN, "assign_measurement", {"measurement_id": pending["id"]}, blocking=True)
            failing.append(True)
            with patch("homeassistant.components.persistent_notification.async_create") as notify:
                await hass.services.async_call(DOMAIN, "assign_measurement", {
                    "measurement_id": pending["id"], "person_id": alex}, blocking=True)
                await hass.async_block_till_done(wait_background_tasks=True)
            self.assertEqual(await owner(pending["id"]), (alex, False))
            self.assertIn("Mi Fitness cannot tell", notify.call_args.args[1])

            # A weighing only HA read over Bluetooth is not in Mi Fitness: assigned here, and uploaded only
            # when uploading is on.
            ble_ms = later + 120_000
            ble_id = f"ms3001:{ble_ms}"
            runtime["archive"]["bluetooth"] = {str(ble_ms): {"weight": 71.0, "kind": "lock", "decoded": {},
                                                             "time": dt.as_local(dt.utc_from_timestamp(ble_ms / 1000)).isoformat()}}
            async_dispatcher_send(hass, "ms3001_history")
            await hass.async_block_till_done()
            await hass.services.async_call(DOMAIN, "assign_measurement", {"measurement_id": ble_id, "person_id": alex},
                                           blocking=True)
            await hass.async_block_till_done(wait_background_tasks=True)
            self.assertEqual(await owner(ble_id), (alex, False))
            uploads = []

            async def upload_weighing(call):
                uploads.append(dict(call.data))
                return {"uploaded": True}
            register(hass, mi, "upload_weighing", upload_weighing, schema=vol.Schema({}, extra=vol.ALLOW_EXTRA), supports_response=SupportsResponse.OPTIONAL)
            await hass.services.async_call(DOMAIN, "assign_measurement", {"measurement_id": ble_id, "person_id": alex},
                                           blocking=True)
            await hass.async_block_till_done(wait_background_tasks=True)
            self.assertEqual(uploads, [{"entry_id": mi.entry_id, "measured_ms": ble_ms, "person_id": "mi_alex"}])
            # One the scale attributed can be given to someone else here too; clearing that returns to the scale's.
            await hass.services.async_call(DOMAIN, "assign_measurement", {
                "measurement_id": mine["id"], "person_id": None}, blocking=True)
            self.assertEqual(await owner(mine["id"]), (alex, False))
            await entries.async_unload(afu.entry_id)

    async def test_xiaomi_ui_binding_and_reload(self):
        from homeassistant.config_entries import ConfigEntryState
        from custom_components.smart_scale.scales.xiaomi_ms3001.binding import load_binding
        from custom_components.smart_scale.scales.xiaomi_ms3001.config import settings

        entries = self.hass.config_entries
        with patch(
            "custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup"
        ) as collector, patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
            flow = await entries.flow.async_init(DOMAIN, context={"source": "user"})
            configure = entries.flow.async_configure
            fid = flow["flow_id"]
            self.assertEqual(flow["menu_options"], ["ms3001", "afu_search"])
            self.assertEqual((await configure(fid, {"next_step_id": "ms3001"}))["menu_options"], ["mi_account", "manual"])
            form = await configure(fid, {"next_step_id": "manual"})
            self.assertEqual(form["step_id"], "manual")
            fields = {"device_id": "12ab", "uid": "123", "mac": "02:00:00:00:00:01", "key": "01" * 16}
            self.assertEqual((await configure(fid, fields))["errors"], {"device_id": "missing_device_id"})
            fields.update(device_id="1234", key="bad")
            self.assertEqual((await configure(fid, fields))["errors"]["base"], "invalid_binding")
            fields["key"] = "01" * 16
            sources = await configure(fid, fields)
            self.assertEqual(sources["step_id"], "sources")
            result = await configure(fid, {"ble_enabled": True, "cloud_enabled": False, "upload_to_mi_fitness": True})
            await self.hass.async_block_till_done()
            entry = result["result"]
            self.assertEqual(entry.state, ConfigEntryState.LOADED)
            self.assertEqual((entry.data["binding"]["owner"], entry.data["upload_to_mi_fitness"]), (True, False))
            self.assertEqual(collector.call_args.args[2], load_binding(self.hass, settings(entry)))
            from homeassistant.const import EntityCategory
            from homeassistant.helpers import entity_registry as er
            from custom_components.smart_scale.scales.xiaomi_ms3001.instance import suffix
            radio = {e.unique_id.removesuffix(suffix(entry)): e.entity_category for e in er.async_entries_for_config_entry(er.async_get(self.hass), entry.entry_id)}
            self.assertEqual(radio, {"ms3001_weight": None, "ms3001_last_seen": EntityCategory.DIAGNOSTIC,
                                     "ms3001_rssi": EntityCategory.DIAGNOSTIC, "ms3001_connected": EntityCategory.DIAGNOSTIC})
            again = await entries.flow.async_init(DOMAIN, context={"source": "user"})
            await configure(again["flow_id"], {"next_step_id": "ms3001"})
            await configure(again["flow_id"], {"next_step_id":"manual"})
            self.assertEqual((await configure(again["flow_id"], fields))["reason"], "already_configured")
            # Reconfigure: a new key for the same scale; the sources stay as they were.
            flow = await entries.flow.async_init(DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id})
            fid = flow["flow_id"]
            self.assertEqual(flow["menu_options"], ["sources", "update_binding", "cloud_login"])
            keys = await configure(fid, {"next_step_id": "update_binding"})
            self.assertEqual(keys["menu_options"], ["mi_account", "manual"])
            await configure(fid, {"next_step_id": "manual"})
            self.assertEqual((await configure(fid, {**fields, "device_id": "4321"}))["errors"], {"device_id": "different_device"})
            done = await configure(fid, {**fields, "key": "02" * 16})
            self.assertEqual(done["reason"], "reconfigure_successful")
            await self.hass.async_block_till_done()
            self.assertEqual(collector.call_args.args[2][1], bytes.fromhex("02" * 16))
            self.assertEqual((entry.data["ble_enabled"], entry.data["cloud_enabled"]), (True, False))
            await entries.async_unload(entry.entry_id)

    async def test_choose_bound_scale_without_enabling_cloud(self):
        from homeassistant.helpers.storage import Store
        from custom_components.smart_scale.scales.xiaomi_ms3001 import flow as config_flow
        item = {"device": "1234", "uid": "123", "key": "01"*16, "owner": True, "mac": "020000000001"}
        other = {**item, "device": "5678", "mac": "020000000002"}
        entries = self.hass.config_entries
        self.hass.config.language = "zh-Hans"  # entry titles follow Home Assistant's language
        with patch.object(
            config_flow, "load_session", AsyncMock(return_value={"uid": "123"})
        ), patch.object(config_flow, "list_bound_scales", AsyncMock(side_effect=[TimeoutError(), {"1234": item, "5678": other}])), patch(
            "custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup"
        ), patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
            flow = await entries.flow.async_init(DOMAIN, context={"source": "user"})
            fid = flow["flow_id"]
            await entries.flow.async_configure(fid, {"next_step_id": "ms3001"})
            choose = await entries.flow.async_configure(fid, {"next_step_id": "mi_account"})
            self.assertEqual(choose["step_id"], "retry_directory")
            choose = await entries.flow.async_configure(fid, {})
            self.assertEqual(choose["step_id"], "choose_scale")
            sources = await entries.flow.async_configure(fid, {"device_id": "1234"})
            self.assertEqual(sources["step_id"], "sources")
            entry = (await entries.flow.async_configure(fid, {"ble_enabled": True, "cloud_enabled": False,
                                                              "upload_to_mi_fitness": False}))["result"]
            await self.hass.async_block_till_done()
            catalog = json.loads((Path(__file__).resolve().parents[1] / "custom_components/smart_scale/frontend/i18n/zh-Hans.json").read_text("utf-8"))
            self.assertEqual(entry.title, catalog["backend"]["titles"]["xiaomi"] + " · 1234")
            self.assertEqual(entry.data["binding"], item)
            self.assertFalse(entry.data["cloud_enabled"])
            self.assertTrue(entry.data["ble_enabled"])
            # Signing in only to read the key keeps nothing once Mi Fitness stays off.
            self.assertIsNone(await Store(self.hass, 1, "ms3001_reconcile.session").async_load())
            await entries.async_unload(entry.entry_id)

    async def test_read_directory_once_and_link_other_platform(self):
        from homeassistant.helpers.storage import Store
        from homeassistant.exceptions import HomeAssistantError
        from custom_components.smart_scale.scales.xiaomi_ms3001 import flow as config_flow

        item = {"device": "1234", "uid": "123", "key": "01"*16, "owner": True, "mac": "020000000001"}
        rows = [{"accountId": 123, "type": 1}, {"accountId": 45, "type": 2, "name": "Rowan",
                 "height": 168, "sex": 2, "weightTarget": 48}]
        entries = self.hass.config_entries
        with patch.object(config_flow, "load_session", AsyncMock(return_value={"uid": "123"})), patch.object(
            config_flow, "list_bound_scales", AsyncMock(return_value={"1234": item})
        ), patch.object(config_flow.FitnessClient, "fetch", AsyncMock(return_value=rows)) as fetch, patch(
            "custom_components.smart_scale.scales.xiaomi_ms3001.ble_input.setup"
        ), patch("homeassistant.setup.async_setup_component", AsyncMock(return_value=True)):
            flow = await entries.flow.async_init(DOMAIN, context={"source": "user"})
            fid = flow["flow_id"]
            await entries.flow.async_configure(fid, {"next_step_id": "ms3001"})
            await entries.flow.async_configure(fid, {"next_step_id": "mi_account"})
            entry = (await entries.flow.async_configure(fid, {"ble_enabled": True, "cloud_enabled": False,
                "upload_to_mi_fitness": False, "read_directory_once": True}))["result"]
            await self.hass.async_block_till_done()
            async def call(service, data, response=False):
                result = await self.hass.services.async_call(DOMAIN, service, data, blocking=True, return_response=response)
                await self.hass.async_block_till_done()
                return result

            directory = (await call("list_xiaomi_household_identities", {}, True))["members"]
            self.assertEqual([e["identity"] for e in directory], ["123:0", "123:45"])
            self.assertEqual(directory[1]["profile"], {"male": False, "height_cm": 168})
            fetch.assert_awaited_once_with("account/list", {"uid": 123, "did": "1234"}, retry=False)
            self.assertIsNone(await Store(self.hass, 1, "ms3001_reconcile.session").async_load())
            profile = {"name": "Local", "sex": "male", "height_cm": 171, "birth_year": 1990}
            mid = (await call("add_member", {**profile, "ms3001_person": "123:45"}, True))["member_id"]
            link = {"member_id": mid, "provider": "other_platform", "identity": "123:45"}
            await call("link_member_identity", link)
            await call("link_member_identity", link)
            with self.assertRaises(HomeAssistantError):
                await call("link_member_identity", {**link, "identity": "different"})
            with self.assertRaises(HomeAssistantError):
                await call("add_member", {**profile, "identity_links": {"other_platform": "123:45"}})
            await call("update_member", {**profile, "member_id": mid, "name": "Renamed"})
            member = (await call("list_measurements", {}, True))["members"][mid]
            self.assertEqual(member["identity_links"], {"xiaomi_mi_fitness": "123:45", "other_platform": "123:45"})
            self.assertEqual((member["name"], member["height_cm"]), ("Renamed", 171))
            await entries.async_unload(entry.entry_id)

    async def test_afu_added_by_hand_while_someone_stands_on_it(self):
        from types import SimpleNamespace
        from homeassistant.components import bluetooth
        from custom_components.smart_scale.scales.afu_fg2508wb.flow import IBEACON

        beacon = SimpleNamespace(address="02:00:00:00:00:01", name="02:00:00:00:00:01",
                                 manufacturer_data={76: IBEACON + bytes.fromhex("00010001c4")})
        stranger = SimpleNamespace(address="02:00:00:00:00:09", name="Phone", manufacturer_data={76: b"\x02\x15" + bytes(20)})
        entries = self.hass.config_entries
        flow = await entries.flow.async_init(DOMAIN, context={"source": "user"})
        fid = flow["flow_id"]
        self.assertEqual((await entries.flow.async_configure(fid, {"next_step_id": "afu_search"}))["step_id"], "afu_search")
        with patch.object(bluetooth, "async_discovered_service_info", return_value=[stranger]):
            self.assertEqual((await entries.flow.async_configure(fid, {}))["errors"], {"base": "afu_not_found"})
        with patch.object(bluetooth, "async_discovered_service_info", return_value=[stranger, beacon]):
            self.assertEqual((await entries.flow.async_configure(fid, {}))["step_id"], "afu_confirm")
        entries.flow.async_abort(fid)

    async def test_qr_sign_in_waits_then_continues_by_itself(self):
        import asyncio
        from custom_components.smart_scale.config_flow import SmartScaleFlow
        from custom_components.smart_scale.vendors.xiaomi import flow as flow_mod
        from custom_components.smart_scale.vendors.xiaomi.account import LoginError

        scanned = asyncio.Event()
        outcomes = [{"uid": 123, "cookies": "serviceToken=t", "ssecurity": "c2VjdXJpdHk="}, LoginError("qr_expired")]

        class FakeLogin:
            login_url = "https://account.xiaomi.com/longPolling/login?id=1"
            cancelled = False

            def start_qr(self):
                return "https://account.xiaomi.com/longPolling/qr?id=1"

            def wait_qr(self):
                asyncio.run_coroutine_threadsafe(scanned.wait(), loop).result()
                outcome = outcomes.pop(0)
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome

            def cancel(self):
                self.cancelled = True

        loop = asyncio.get_running_loop()
        flow = SmartScaleFlow()
        flow.hass, flow.handler, flow.flow_id = self.hass, DOMAIN, "f1"
        with patch.object(flow_mod, "Login", FakeLogin), patch.object(flow, "commit", AsyncMock(return_value="committed")) as commit:
            waiting = await flow.async_step_qr()
            self.assertEqual((waiting["type"], waiting["progress_action"]), ("progress", "qr_scan"))
            self.assertIn("longPolling/qr", waiting["description_placeholders"]["image"])
            scanned.set()
            await flow.qr_task
            self.assertEqual((await flow.async_step_qr())["type"], "progress_done")
            self.assertEqual(await flow.async_step_qr_done(), "committed")
            commit.assert_awaited_once_with({"uid": 123, "cookies": "serviceToken=t", "ssecurity": "c2VjdXJpdHk="})

            await flow.async_step_qr()  # a new code; this time it expires
            await asyncio.wait([flow.qr_task])
            retry = await flow.async_step_qr_done()
            self.assertEqual((retry["step_id"], retry["errors"]), ("qr_retry", {"base": "qr_expired"}))
            with patch.object(flow, "async_step_login", AsyncMock(return_value="password")):
                self.assertEqual(await flow.async_step_qr_retry({"use_password": True}), "password")
            flow.attempt = FakeLogin()
            flow.async_remove()
            self.assertTrue(flow.attempt.cancelled)

    async def test_expired_token_is_renewed_with_the_pass_token(self):
        from custom_components.smart_scale.vendors.xiaomi import account as login_mod, session as reconcile
        from custom_components.smart_scale.vendors.xiaomi.account import LoginError

        session = {"uid": 123, "cookies": "serviceToken=old", "ssecurity": "x", "pass_token": "PT", "device_id": "d", "members": []}
        fresh = {"uid": 123, "cookies": "serviceToken=new", "ssecurity": "y", "pass_token": "PT2", "device_id": "d"}
        with patch.object(login_mod.Login, "refresh", return_value=fresh):
            self.assertTrue(await reconcile.renew_session(self.hass, session))
        self.assertEqual((session["cookies"], session["pass_token"], session["members"]), ("serviceToken=new", "PT2", []))
        self.assertEqual((await reconcile.load_session(self.hass))["cookies"], "serviceToken=new")
        with patch.object(login_mod.Login, "refresh", side_effect=LoginError("expired_pass")):
            self.assertFalse(await reconcile.renew_session(self.hass, session))
        with patch.object(login_mod.Login, "refresh", return_value={**fresh, "uid": 999}):
            self.assertFalse(await reconcile.renew_session(self.hass, session))  # never switch accounts
        self.assertFalse(await reconcile.renew_session(self.hass, {"uid": 123, "cookies": "c"}))

    def test_discovery_with_missing_id_aliases(self):
        from custom_components.smart_scale.vendors.xiaomi.devices import binding_device_id

        for key in ("did", "sid", "identifier"):
            with self.subTest(key=key):
                self.assertEqual(binding_device_id({key: 123}, ""), "123")
                self.assertIsNone(binding_device_id({key: 123}, "456"))
        self.assertIsNone(binding_device_id({}, ""))

    def test_directory_response_with_trailing_newline(self):
        import json
        from custom_components.smart_scale.vendors.xiaomi.fitness import b64, crypt, decode_response
        key = bytes(range(32))
        inner = {"code": 0, "result": {"list": [{"type": 1}]}}
        outer = {"code": 0, "result": {"resp": json.dumps(inner)}}
        body = b64(crypt(key, json.dumps(outer).encode())).encode() + b"\r\n"
        self.assertEqual(decode_response(body, key, "ble_binding"), [{"type": 1}])

    async def test_directory_stops_on_short_or_replayed_page(self):
        from unittest.mock import MagicMock
        from custom_components.smart_scale.vendors.xiaomi import devices as bound_scales
        from custom_components.smart_scale.scales.xiaomi_ms3001.flow import list_bound_scales

        owner = {"did": 123, "type": 1, "model": "yunmai.scales.ms3001",
                 "detail": {"mac": "020000000001", "encryptKey": "01" * 16}}
        full = [owner] + [{"did": n} for n in range(49)]
        for pages in ([[owner]], [full, full], [full, [{"did": 999}]]):
            client = MagicMock()
            response = client.post.return_value.__aenter__.return_value
            response.status = 200
            response.raise_for_status = MagicMock()
            with patch.object(bound_scales, "async_get_clientsession", return_value=client), patch.object(
                bound_scales, "request_form", return_value=({}, bytes(32))
            ), patch.object(bound_scales, "decode_response", side_effect=pages):
                result = await list_bound_scales(self.hass, {"uid": "1", "cookies": "test"})
            self.assertEqual(list(result), ["123"])
            self.assertEqual(client.post.call_count, len(pages))
