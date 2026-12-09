'use strict';
'require view';
'require form';
'require poll';
'require rpc';
'require uci';
'require ui';

const getStatus = rpc.declare({ object: 'luci.iprint', method: 'status', reject: true });
const getLog = rpc.declare({ object: 'luci.iprint', method: 'log', reject: true });
const control = rpc.declare({
	object: 'luci.iprint', method: 'control', params: ['action'], reject: true
});
const getNetworks = rpc.declare({
	object: 'network.interface', method: 'dump', expect: { interface: [] }, reject: true
});

function button(label, click, disabled) {
	return E('button', {
		type: 'button', class: 'btn cbi-button cbi-button-action',
		disabled: disabled || null,
		click: ui.createHandlerFn(null, async () => {
			try {
				await click();
			} catch (error) {
				ui.addNotification(null, E('p', {}, [error.message]), 'error');
			}
		})
	}, [label]);
}

function statusRow(label, value) {
	return E('tr', { class: 'tr' }, [
		E('th', { class: 'th left', scope: 'row' }, [label]),
		E('td', { class: 'td left' }, [value])
	]);
}

async function showLog() {
	const result = await getLog();
	if (result.error)
		throw new Error(_('Could not read the bridge log.'));

	ui.showModal(_('Recent bridge log'), [
		E('pre', { style: 'max-height:55vh;overflow:auto;white-space:pre-wrap' },
			[result.text || _('No bridge messages in the last 250 system log entries.')]),
		E('div', { class: 'right' }, [button(_('Close'), ui.hideModal)])
	]);
}

function renderStatus(state, act, busy) {
	if (!state || state.error)
		return E('p', {}, [_('Service status is unavailable. Retrying…')]);

	const readOnly = !L.hasViewPermission() || busy;
	const stopped = !state.printer && !state.discovery;
	const endpoint = state.address ? 'ipp://' + state.address + ':8631/ipp/print' : '—';
	return E('div', {}, [
		E('table', { class: 'table' }, [
			statusRow(_('IPP server'), state.printer ? _('Running') : _('Stopped')),
			statusRow(_('Discovery publisher'), !state.discovery ? _('Stopped')
				: state.avahi ? _('Running') : _('Waiting for the Avahi daemon')),
			statusRow(_('Start at boot'), state.boot ? _('Enabled') : _('Disabled')),
			statusRow(_('IPP address'), E('code', {}, [endpoint]))
		]),
		E('div', { class: 'cbi-section-node' }, [
			button(_('Start'), () => act('start'), readOnly || !state.enabled || !stopped), ' ',
			button(_('Restart'), () => act('restart'), readOnly || !state.enabled || stopped), ' ',
			button(_('Stop'), () => act('stop'), readOnly || stopped), ' ',
			state.boot
				? button(_('Disable startup'), () => act('disable'), readOnly)
				: button(_('Enable and start at boot'), () => act('enable'), readOnly || !state.enabled),
			' ', button(_('View log'), showLog)
		])
	]);
}

return view.extend({
	load() {
		return Promise.all([uci.load('iprint'), getNetworks()]);
	},

	async render(data) {
		const map = new form.Map('iprint');
		const section = map.section(form.NamedSection, 'main', 'bridge', _('Setup'),
			_('Enable printing and save your settings with Save & Apply. For automatic startup, choose Enable and start at boot. This also starts and enables D-Bus and Avahi for discovery.'));

		let option = section.option(form.Flag, 'enabled', _('Enable printing'));
		option.rmempty = false;
		option.cfgvalue = (sid) =>
			['1', 'on', 'yes', 'true', 'enabled'].includes(uci.get('iprint', sid, 'enabled')) ? '1' : '0';

		option = section.option(form.Value, 'printer_ip', _('Printer IPv4 address'),
			_('Use the Wi-Fi address of the Brother HL-1210W.'));
		option.placeholder = '192.168.1.50';
		option.datatype = 'ip4addr("nomask")';
		option.rmempty = false;
		option.depends('enabled', '1');
		option.retain = true;

		option = section.option(form.ListValue, 'interface', _('Listening network'),
			_('Choose a trusted LAN. Clients on this network can print without a password.'));
		option.default = 'lan';
		option.rmempty = false;
		const names = new Set(data[1].map(network => network.interface));
		names.delete('loopback');
		names.add(uci.get('iprint', 'main', 'interface') || 'lan');
		Array.from(names).sort().forEach(name => option.value(name));

		option = section.option(form.Value, 'name', _('Advertised printer name'));
		option.default = 'Brother HL-1210W';
		option.rmempty = false;
		option.validate = (sid, value) => {
			if (!value.trim() || /^-|[\x00-\x1f\x7f]/.test(value))
				return _('Enter a printer name without a leading dash or control characters.');
			return new TextEncoder().encode(value).length <= 63 || _('Use at most 63 bytes for the discovery name.');
		};

		const panel = E('div', {}, [_('Loading status…')]);
		let current, busy = false, revision = 0;
		function draw() {
			panel.replaceChildren(renderStatus(current, act, busy));
		}
		async function refresh() {
			const request = ++revision;
			const next = await getStatus().catch(() => null);
			if (request === revision && JSON.stringify(next) !== JSON.stringify(current)) {
				current = next;
				draw();
			}
		}
		async function act(action) {
			if (busy) return;
			busy = true;
			++revision;
			draw();
			try {
				const result = await control(action);
				if (!result.ok) {
					const message = result.error === 'disabled'
						? _('Enable printing and apply the settings first.')
						: _('Service action failed (%s). Check the bridge log.').format(result.error || action);
					throw new Error(message);
				}
			} finally {
				await refresh();
				busy = false;
				draw();
			}
		}

		const node = await map.render();
		const status = E('div', { class: 'cbi-section' }, [E('h3', {}, [_('Status')]), panel]);
		await refresh();
		poll.add(() => busy ? Promise.resolve() : refresh(), 5);
		return E('div', {}, [E('h2', {}, [_('Printer Bridge')]), status, node]);
	}
});
