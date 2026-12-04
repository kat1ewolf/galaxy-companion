// SPDX-License-Identifier: MIT
//
// A quick settings toggle for the device's torch, with a brightness slider.
//
// Galaxy Companion's service does the switching (its Flashlight1 interface,
// docs/dbus-api.md), as for button actions, and knows which LED the device
// profile names, so nothing here is tied to a device.  Without a torch the
// interface says so and no toggle is added.  (Started from the Galaxy Tab S9
// Ultra port's own flashlight extension.)

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import GObject from 'gi://GObject';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';
import * as QuickSettings from 'resource:///org/gnome/shell/ui/quickSettings.js';
import {Slider} from 'resource:///org/gnome/shell/ui/slider.js';

// The Tab S9 Ultra port's torch icon, shipped by Galaxy Companion.
const ICON = 'galaxy-companion-flashlight-symbolic';

// The same built-in catalogue the app uses (see the dual boot extension).
const CATALOGUE = {
    'Flashlight': {es: 'Linterna', fr: 'Lampe torche', de: 'Taschenlampe', it: 'Torcia', pt: 'Lanterna'},
};
// The language the desktop shows, not just the locale: a system set to
// es_ES without GNOME's Spanish translations shows English, and so does this
// toggle. The first wanted language that gnome-shell has a catalogue for and
// CATALOGUE knows wins (as Galaxy Companion's app decides); English otherwise.
function desktopLanguage() {
    const known = new Set(Object.values(CATALOGUE).flatMap(Object.keys));
    const dirs = ['/usr/share/locale', '/usr/share/locale-langpack'];
    // gettext ignores LANGUAGE under the C locale; GLib's list does not
    const main = GLib.getenv('LC_ALL') || GLib.getenv('LC_MESSAGES') || GLib.getenv('LANG') || 'C';
    if (main === 'C' || main === 'POSIX' || main.startsWith('C.'))
        return 'en';
    for (const name of GLib.get_language_names_with_category('LC_MESSAGES')) {
        if (name === 'C' || name === 'POSIX' || name.startsWith('C.'))
            break;
        const code = name.split(/[_.@-]/)[0].toLowerCase();
        if (code === 'en')
            return 'en';
        if (known.has(code) && dirs.some(dir => GLib.file_test(
            `${dir}/${name}/LC_MESSAGES/gnome-shell.mo`, GLib.FileTest.EXISTS)))
            return code;
    }
    return 'en';
}

const LANG = desktopLanguage();

function _(message) {
    return CATALOGUE[message]?.[LANG] ?? message;
}

// Galaxy Companion's D-Bus API for desktop integrations (docs/dbus-api.md):
// the service reads and drives the LED; this tile only shows and asks.
const BUS_NAME = 'io.github.agcarbajo.GalaxyCompanion.Hardware';
const OBJECT_PATH = '/io/github/agcarbajo/GalaxyCompanion/Hardware';
const FLASHLIGHT = 'io.github.agcarbajo.GalaxyCompanion.Flashlight1';

function openProxy() {
    try {
        const proxy = Gio.DBusProxy.new_for_bus_sync(
            Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, null,
            BUS_NAME, OBJECT_PATH, FLASHLIGHT, null);
        if (!proxy.get_cached_property('Available')?.unpack()) {
            console.log('Flashlight: no toggle: this device has no torch');
            return null;
        }
        return proxy;
    } catch (error) {
        console.log(`Flashlight: no toggle: ${error.message}`);
        return null;
    }
}

const BrightnessItem = GObject.registerClass(
class BrightnessItem extends PopupMenu.PopupBaseMenuItem {
    constructor(onChange) {
        super({activate: false});

        this._onChange = onChange;
        this._updating = false;

        this.add_child(new St.Icon({style_class: 'popup-menu-icon', icon_name: ICON}));

        this._slider = new Slider(0);
        this._slider.x_expand = true;
        this._slider.connect('notify::value', () => {
            if (!this._updating)
                this._onChange(this.level);
        });
        this.add_child(this._slider);

        // The row is the slider, as with the sound and display sliders.
        this.connect('key-press-event',
            (actor, event) => this._slider.emit('key-press-event', event));
    }

    // Levels are on the API's 1-255 scale.
    get level() {
        return Math.max(1, Math.round(this._slider.value * 255));
    }

    setLevel(level) {
        this._updating = true;
        this._slider.value = Math.min(1, Math.max(0, level / 255));
        this._updating = false;
    }
});

const FlashlightToggle = GObject.registerClass(
class FlashlightToggle extends QuickSettings.QuickMenuToggle {
    constructor(proxy) {
        super({title: _('Flashlight'), iconName: ICON, toggleMode: true});

        this._proxy = proxy;
        this._syncing = false;

        this.menu.setHeader(ICON, _('Flashlight'));
        this._brightness = new BrightnessItem(level => this._setLevel(level));
        this.menu.addMenuItem(this._brightness);

        this._checkedId = this.connect('notify::checked', () => {
            if (!this._syncing)
                this._call('SetLevel', new GLib.Variant('(u)', [this.checked ? this._preferred : 0]));
        });
        // Whoever changed the LED (a button action, Galaxy Companion, another
        // tile), the service says so here.
        this._propertiesId = this._proxy.connect('g-properties-changed', () => this._sync());
        this._sync();
    }

    get _preferred() {
        return this._proxy.get_cached_property('PreferredLevel')?.unpack() ?? 128;
    }

    _sync() {
        const level = this._proxy.get_cached_property('Level')?.unpack() ?? 0;
        this._syncing = true;
        this.checked = level > 0;
        this._syncing = false;
        this._brightness.setLevel(level || this._preferred);
        this.subtitle = level ? `${Math.round(100 * level / 255)}%` : null;
    }

    _setLevel(level) {
        // Off stays off; the level is remembered for the next time it lights.
        if (this.checked)
            this._call('SetLevel', new GLib.Variant('(u)', [level]));
    }

    _call(method, args) {
        this._proxy.call(method, args, Gio.DBusCallFlags.NONE, -1, null, (proxy, result) => {
            try {
                proxy.call_finish(result);
            } catch (error) {
                console.error(`Flashlight: ${error.message}`);
                this._sync();
            }
        });
    }

    turnOff() {
        this._call('Off', null);
    }

    destroy() {
        if (this._checkedId) {
            this.disconnect(this._checkedId);
            this._checkedId = 0;
        }
        if (this._propertiesId) {
            this._proxy.disconnect(this._propertiesId);
            this._propertiesId = 0;
        }
        super.destroy();
    }
});

const FlashlightIndicator = GObject.registerClass(
class FlashlightIndicator extends QuickSettings.SystemIndicator {
    constructor(proxy) {
        super();

        this._toggle = new FlashlightToggle(proxy);
        this.quickSettingsItems.push(this._toggle);

        // The status icon follows the toggle, which follows the LED.
        this._indicator = this._addIndicator();
        this._indicator.icon_name = ICON;
        this._indicator.visible = this._toggle.checked;
        this._checkedId = this._toggle.connect('notify::checked', () => {
            this._indicator.visible = this._toggle.checked;
        });
    }

    destroy() {
        // Locking the screen disables extensions: no torch left on behind it.
        this._toggle.turnOff();
        if (this._checkedId) {
            this._toggle.disconnect(this._checkedId);
            this._checkedId = 0;
        }
        this.quickSettingsItems.forEach(item => item.destroy());
        super.destroy();
    }
});

export default class FlashlightExtension extends Extension {
    enable() {
        const proxy = openProxy();
        if (!proxy)
            return;
        this._indicator = new FlashlightIndicator(proxy);
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
    }

    disable() {
        this._indicator?.destroy();
        this._indicator = null;
    }
}
