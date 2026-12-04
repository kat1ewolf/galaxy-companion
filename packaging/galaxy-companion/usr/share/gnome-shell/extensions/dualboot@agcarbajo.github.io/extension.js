// SPDX-License-Identifier: MIT
//
// A quick settings entry that restarts the device into the other system.
//
// It owns no logic of its own: Galaxy Companion's service reads and switches
// the boot set through its DualBoot1 interface (docs/dbus-api.md), with the
// same helpers and polkit rules as the Galaxy Companion window. So the toggle
// cannot do anything the app cannot, and the password prompt that polkit
// raises is the confirmation step.

import GObject from 'gi://GObject';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import {QuickToggle, SystemIndicator} from 'resource:///org/gnome/shell/ui/quickSettings.js';

const BUS_NAME = 'io.github.agcarbajo.GalaxyCompanion.Hardware';
const OBJECT_PATH = '/io/github/agcarbajo/GalaxyCompanion/Hardware';
const DUALBOOT = 'io.github.agcarbajo.GalaxyCompanion.DualBoot1';

// The same built-in catalogue the app uses, for the same reason: shipping .mo
// files for three visible strings is more machinery than it is worth, and this
// keeps the extension translated without a build step.
const CATALOGUE = {
    'Dual boot': {
        es: 'Arranque dual', fr: 'Double démarrage', de: 'Dual-Boot',
        it: 'Avvio doppio', pt: 'Arranque duplo',
    },
    'Writing the boot partitions…': {
        es: 'Escribiendo las particiones de arranque…',
        fr: 'Écriture des partitions de démarrage…',
        de: 'Boot-Partitionen werden geschrieben…',
        it: 'Scrittura delle partizioni di avvio…',
        pt: 'A escrever as partições de arranque…',
    },
    'The system was not changed.': {
        es: 'No se ha cambiado de sistema.',
        fr: 'Le système n’a pas été changé.',
        de: 'Das System wurde nicht gewechselt.',
        it: 'Il sistema non è stato cambiato.',
        pt: 'O sistema não foi alterado.',
    },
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

const DualBootToggle = GObject.registerClass(
class DualBootToggle extends QuickToggle {
    _init() {
        super._init({
            title: _('Dual boot'),
            iconName: 'drive-multidisk-symbolic',
            // A button, not a state: pressing it reboots, and there is nothing
            // to leave switched on afterwards.
            toggleMode: false,
        });

        this._target = null;
        this._busy = false;
        this._proxy = null;
        this.visible = false;

        this.connect('clicked', () => this._switch());
        this._destroyed = false;
        this.connect('destroy', () => {
            this._destroyed = true;
            if (this._proxy && this._changedId)
                this._proxy.disconnect(this._changedId);
            if (this._proxy && this._ownerId)
                this._proxy.disconnect(this._ownerId);
            this._proxy = null;
        });
        Gio.DBusProxy.new_for_bus(
            Gio.BusType.SESSION, Gio.DBusProxyFlags.NONE, null,
            BUS_NAME, OBJECT_PATH, DUALBOOT, null, (_source, result) => {
                if (this._destroyed)     // disabled before the bus answered
                    return;
                try {
                    this._proxy = Gio.DBusProxy.new_for_bus_finish(result);
                } catch (error) {
                    console.log(`dualboot: no toggle: ${error.message}`);
                    return;
                }
                this._changedId = this._proxy.connect('g-properties-changed', () => this._sync());
                // The service restarting: its properties come back with it.
                this._ownerId = this._proxy.connect('notify::g-name-owner', () => this._sync());
                this._sync();
            });
    }

    _property(name, fallback) {
        return this._proxy?.get_cached_property(name)?.deepUnpack() ?? fallback;
    }

    _sync() {
        // The service reads the boot set once the session may (polkit) and
        // announces it; until then, and with one system, there is nothing to
        // switch to, so the toggle stays out of the menu rather than sitting
        // there dead.
        const next = this._property('Next', '');
        const others = this._property('Systems', [])
            .filter(([id, _label, _kind, complete]) => complete && id !== next);
        if (!this._property('Available', false) || others.length === 0) {
            this.visible = false;
            this._target = null;
            return;
        }
        const [id, label] = others[0];
        this._target = {id, label};
        this.subtitle = label;
        this.visible = true;
    }

    _switch() {
        if (this._busy || !this._target || !this._proxy)
            return;
        this._busy = true;
        this.checked = true;
        Main.notify(_('Dual boot'), _('Writing the boot partitions…'));
        // No timeout: the password prompt waits for the user, and writing
        // the partitions takes a while.
        this._proxy.call('SwitchTo', new GLib.Variant('(sb)', [this._target.id, true]),
            Gio.DBusCallFlags.NONE, GLib.MAXINT32, null, (proxy, result) => {
                try {
                    proxy.call_finish(result);
                } catch (error) {
                    console.log(`dualboot: switch failed: ${error.message}`);
                    Main.notifyError(_('Dual boot'), _('The system was not changed.'));
                }
                if (this._destroyed)
                    return;
                this._busy = false;
                this.checked = false;
            });
    }
});

const DualBootIndicator = GObject.registerClass(
class DualBootIndicator extends SystemIndicator {
    _init() {
        super._init();
        this._toggle = new DualBootToggle();
        this.quickSettingsItems.push(this._toggle);
    }
});

export default class DualBootExtension extends Extension {
    enable() {
        this._indicator = new DualBootIndicator();
        Main.panel.statusArea.quickSettings.addExternalIndicator(this._indicator);
    }

    disable() {
        this._indicator?.quickSettingsItems.forEach(item => item.destroy());
        this._indicator?.destroy();
        this._indicator = null;
    }
}
