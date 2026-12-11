"""NexaAura Python Runner GUI automation script for NexaBrowser v1.7.8+.

Two independent systems run concurrently after clicking Start:
1. Fixed Profile 1 Worker (1st Link loop):
   - Applies selected UA-1 (1/2/3, if provided) to Fixed Profile 1 before starting.
   - Reads the top number (index 0) from Save pasted numbers.
   - Loads 1st Link, handles late-appearing "Allow all..." banners (settle check + pre-action double-check),
     waits random Action Time before filling the input below "Enter your", waits random Action Time
     before clicking "Search".
   - If "Create new account" appears: saves the number to Lucky Numbers and removes
     it from Save pasted numbers, then continues to the next cycle.
   - Otherwise: removes the top number from Save pasted numbers and continues.

2. Lucky Numbers Watcher -> Profile Sequence Runner (Single or Parallel):
   - Watches Lucky Numbers independently. As soon as any number exists in Lucky Numbers,
     starts creating and running `Profile Number` new profiles (regardless of how many
     numbers are currently in Lucky Numbers).
   - Single mode: runs 1 profile at a time sequentially until `Profile Number` is reached.
   - Parallel mode: runs up to `Parallel Count` (default 3) profiles concurrently; as soon
     as one profile finishes, the next profile starts to fill the slot until `Profile Number`
     is reached.
   - Window Layout:
     * Sub Profile OFF: 3-column cascade across the full display height.
     * Sub Profile ON: 3-column, 2-row cascade — Top row (~2/3 height) for Main Profiles,
       Bottom row (~1/3 compact height) for Sub Profiles.
   - Applies selected UA-2 (1/2, if provided) to every newly created Main Profile before loading 2nd Link.
   - Handles late-appearing "Allow all..." banners in both Main Profile and Sub Profile.
   - Waits random Action Time (min_ms-max_ms) before EVERY fill/select/click action.
   - Claims the topmost 'N' state number from Lucky Numbers, marks it 'U', fills it, and clicks Next.
   - Reads password from Password extension, fills it, clicks Next, clicks Save, clicks I agree,
     selects Send code via SMS, clicks Continue, then loops (receive -> Resend) `resend-1P` times.
   - If Sub Profile toggle is ON: after the Main Profile finishes its last step, opens its
     Sub Profile in the bottom row, applies selected UA-1, loads 1st Link, handles "Allow all...",
     fills the exact same claimed Lucky Number below "Enter your", clicks Search, clicks
     "another" -> SMS -> Continue, then loops (another -> SMS -> Continue) `resend sub` times.
   - All Main and Sub Profile windows remain open after completion.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import ctypes
from ctypes import wintypes
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox
from typing import Any, Callable, Optional

from nexa_browser import NexaAutomationError, NexaBrowser


# ==============================================================================
# Pre-filled GUI Inputs (Edit here; these will appear in GUI and stay editable)
# ==============================================================================
DEFAULT_FIRST_URL = "https://m.facebook.com/login/identify/"
DEFAULT_SECOND_URL = "https://m.facebook.com/reg/#"

DEFAULT_UA1_1 = "Mozilla/5.0 (Linux; Android 16; motorola edge 50 fusion Build/W1UUIS36H.110-42-6) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/159.0.8154.74 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/590.0.0.3.111;IABMV/1;]"
DEFAULT_UA1_2 = "Mozilla/5.0 (Linux; Android 16; motorola edge 50 fusion Build/W1UUIS36H.110-42-6; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/158.0.8127.92 Mobile Safari/537.36[FBAN/EMA;FBLC/en_US;FBAV/541.0.0.4.111;FBCX/modulariab;]"
DEFAULT_UA1_3 = "Mozilla/5.0 (Linux; Android 16; motorola edge 50 fusion Build/W1UUIS36H.110-42-6; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/158.0.8127.92 Mobile Safari/537.36 [FB_IAB/FB4A;FBAV/589.0.0.118.98;]"

DEFAULT_UA2_1 = "Mozilla/5.0 (Linux; Android 9; SM-A205YN Build/PPR1.180610.011; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/80.0.3987.99 Mobile Safari/537.36 [FBAN/DiscoverApp;FBAV/2.0.0.0.1266;]"
DEFAULT_UA2_2 = "Mozilla/5.0 (Linux; Android 16; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.4370.61 Mobile Safari/537.36"
# ==============================================================================


GRID_GAP_PX = 12

# Win32 window positioning constants
SW_RESTORE = 9
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SPI_GETWORKAREA = 0x0030
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080

FIRST_NAMES = [
    "Arden", "Auden", "Aven", "Bellamy", "Berkeley", "Bowie", "Brighton", "Britton",
    "Bryar", "Callaway", "Campbell", "Cedar", "Channing", "Clarke", "Cove", "Cree",
    "Cypress", "Darby", "Daylin", "Denali", "Devyn", "Dru", "Ellery", "Ellington",
    "Ellison", "Emry", "Ever", "Gentry", "Golden", "Halen", "Halston", "Hartley",
    "Hollis", "Honor", "Huntley", "Jules", "Kit", "Larkin", "Lowen", "Lux",
    "Marlow", "Payson", "Reilly", "Ridley", "Rooney", "Rumi", "Storm", "Timber",
    "True", "Kacey",
]

SURNAMES = [
    "Drewno", "Brodish", "Hogeback", "Keeto", "Pyett", "Utendorf", "Czapiga", "Eganhouse",
    "Grosky", "Neumer", "Pearrell", "Schwatka", "Sholts", "Wineteer", "Diethrich", "Dinome",
    "Fulgium", "Graack", "Kipphut", "Logatto", "Ovaska", "Sackler", "Schineller", "Scholtus",
    "Shinkawa", "Sobierajski", "Stinski", "Stumvoll", "Swalla", "Woelfer", "Barrintos", "Bausell",
    "Betchan", "Bevenue", "Cernick", "Clauder", "Coraza", "Dettmers", "Espinoca", "Giurleo",
    "Goodbrake", "Grasha", "Harakas", "Himmelmann", "Opala", "Tamar", "Byan", "Drefs",
    "Dursi", "Feek",
]


FIND_ALLOW_ALL_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 10 && rect.height > 10;
    };

    document.querySelectorAll('[data-nexa-target="allow-all-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const selectors = 'button, input[type="submit"], input[type="button"], [role="button"], a, div, span';
    const candidates = Array.from(document.querySelectorAll(selectors));

    // Prefer exact/direct interactive controls first, then inner text containers
    let best = null;
    for (const el of candidates) {
        if (!isVisible(el) || el.disabled) continue;
        const aria = (el.getAttribute('aria-label') || '').replace(/\s+/g, ' ').trim().toLowerCase();
        const rawText = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();

        const matchesAria = aria.length > 0 && aria.length <= 80 && /^allow\s+all\b/.test(aria);
        const matchesText = rawText.length > 0 && rawText.length <= 80 && /^allow\s+all\b/.test(rawText);

        if (matchesAria || matchesText) {
            const clickable = el.closest('button, [role="button"], a, input[type="submit"], input[type="button"]') || el;
            if (!isVisible(clickable)) continue;
            // Prefer the most specific (smallest) matching element
            if (!best) {
                best = clickable;
            } else {
                const br = best.getBoundingClientRect();
                const cr = clickable.getBoundingClientRect();
                if ((cr.width * cr.height) < (br.width * br.height)) {
                    best = clickable;
                }
            }
        }
    }

    if (best) {
        best.setAttribute('data-nexa-target', 'allow-all-btn');
        return true;
    }
    return false;
})()
"""

CLICK_ALLOW_ALL_FALLBACK_JS = r"""
(() => {
    const el = document.querySelector('[data-nexa-target="allow-all-btn"]');
    if (!el) return false;
    el.scrollIntoView({ block: 'center', inline: 'center' });
    el.click();
    return true;
})()
"""

FIND_INPUT_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const excludedTypes = new Set([
        'hidden', 'submit', 'button', 'reset', 'checkbox', 'radio', 'file', 'image'
    ]);

    const candidates = Array.from(document.querySelectorAll('input, textarea')).filter((el) => {
        if (el.disabled || el.readOnly) return false;
        if (el.tagName === 'INPUT' && excludedTypes.has((el.type || 'text').toLowerCase())) {
            return false;
        }
        return isVisible(el);
    });

    if (candidates.length === 0) return false;

    document.querySelectorAll('[data-nexa-target="number-input"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const labelNodes = Array.from(document.querySelectorAll('label, h1, h2, h3, h4, p, div, span'))
        .filter((el) => isVisible(el) && /enter\s+your/i.test((el.textContent || '').trim()));

    let chosen = null;
    if (labelNodes.length > 0) {
        let bestDist = Infinity;
        for (const label of labelNodes) {
            const lr = label.getBoundingClientRect();
            for (const input of candidates) {
                const ir = input.getBoundingClientRect();
                const dy = ir.top - lr.bottom;
                if (dy >= -10 && dy < bestDist) {
                    bestDist = dy;
                    chosen = input;
                }
            }
        }
    }

    if (!chosen) {
        chosen = candidates[0];
    }

    chosen.setAttribute('data-nexa-target', 'number-input');
    return true;
})()
"""

FIND_SEARCH_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="search-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label === 'search') {
            el.setAttribute('data-nexa-target', 'search-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_ANOTHER_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="another-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label.length > 0 && label.length <= 80 && /\banother\b/.test(label)) {
            el.setAttribute('data-nexa-target', 'another-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_SUB_SMS_OPTION_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="sub-sms-option"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const candidates = Array.from(
        document.querySelectorAll('label, [role="radio"], [role="button"], button, div, span')
    );

    for (const el of candidates) {
        if (!isVisible(el)) continue;
        const text = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
        if (text.length > 0 && text.length <= 120 && /\bsms\b/.test(text) && !/whatsapp/.test(text)) {
            const clickable = el.closest('label, [role="radio"], [role="button"], button') || el;
            clickable.setAttribute('data-nexa-target', 'sub-sms-option');
            return true;
        }
    }
    return false;
})()
"""

FIND_GET_STARTED_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="get-started-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label === 'get started') {
            el.setAttribute('data-nexa-target', 'get-started-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_NAME_FIELDS_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const excludedTypes = new Set([
        'hidden', 'submit', 'button', 'reset', 'checkbox', 'radio', 'file', 'image'
    ]);

    const inputs = Array.from(document.querySelectorAll('input')).filter((el) => {
        if (el.disabled || el.readOnly) return false;
        if (excludedTypes.has((el.type || 'text').toLowerCase())) return false;
        return isVisible(el);
    });

    if (inputs.length < 2) return false;

    document.querySelectorAll('[data-nexa-target="first-name-input"], [data-nexa-target="surname-input"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const getHint = (el) => {
        const parts = [
            el.getAttribute('placeholder') || '',
            el.getAttribute('aria-label') || '',
            el.getAttribute('name') || '',
            el.id || '',
        ];
        if (el.id) {
            const lbl = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
            if (lbl) parts.push(lbl.textContent || '');
        }
        const parent = el.closest('label, div');
        if (parent) parts.push(parent.textContent || '');
        return parts.join(' ').replace(/\s+/g, ' ').trim().toLowerCase();
    };

    let firstInput = null;
    let surnameInput = null;

    for (const el of inputs) {
        const hint = getHint(el);
        if (!firstInput && /first\s*name|firstname/.test(hint)) {
            firstInput = el;
        } else if (!surnameInput && /surname|last\s*name|lastname/.test(hint)) {
            surnameInput = el;
        }
    }

    if (!firstInput || !surnameInput) {
        const sorted = [...inputs].sort((a, b) => {
            const ra = a.getBoundingClientRect();
            const rb = b.getBoundingClientRect();
            if (Math.abs(ra.top - rb.top) < 30) return ra.left - rb.left;
            return ra.top - rb.top;
        });
        firstInput = firstInput || sorted[0];
        surnameInput = surnameInput || sorted.find((el) => el !== firstInput) || null;
    }

    if (!firstInput || !surnameInput) return false;

    firstInput.setAttribute('data-nexa-target', 'first-name-input');
    surnameInput.setAttribute('data-nexa-target', 'surname-input');
    return true;
})()
"""

FIND_DOB_INPUT_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const excludedTypes = new Set([
        'hidden', 'submit', 'button', 'reset', 'checkbox', 'radio', 'file', 'image'
    ]);

    const inputs = Array.from(document.querySelectorAll('input')).filter((el) => {
        if (el.disabled || el.readOnly) return false;
        if (excludedTypes.has((el.type || 'text').toLowerCase())) return false;
        return isVisible(el);
    });

    if (inputs.length === 0) return false;

    document.querySelectorAll('[data-nexa-target="dob-input"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    let chosen = inputs.find((el) => (el.type || '').toLowerCase() === 'date');
    if (!chosen) {
        chosen = inputs.find((el) => /\d{1,2}\/\d{1,2}\/\d{4}|\d{4}-\d{2}-\d{2}/.test(el.value || ''));
    }
    if (!chosen && inputs.length === 1) {
        chosen = inputs[0];
    }

    if (!chosen) return false;
    chosen.setAttribute('data-nexa-target', 'dob-input');
    return true;
})()
"""

FIND_LUCKY_FIELD_INPUT_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const excludedTypes = new Set([
        'hidden', 'submit', 'button', 'reset', 'checkbox', 'radio', 'file', 'image'
    ]);

    const inputs = Array.from(document.querySelectorAll('input, textarea')).filter((el) => {
        if (el.disabled || el.readOnly) return false;
        if (el.tagName === 'INPUT' && excludedTypes.has((el.type || 'text').toLowerCase())) {
            return false;
        }
        return isVisible(el);
    });

    if (inputs.length === 0) return false;

    document.querySelectorAll('[data-nexa-target="lucky-number-input"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    inputs[0].setAttribute('data-nexa-target', 'lucky-number-input');
    return true;
})()
"""

FIND_PASSWORD_INPUT_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const excludedTypes = new Set([
        'hidden', 'submit', 'button', 'reset', 'checkbox', 'radio', 'file', 'image'
    ]);

    const inputs = Array.from(document.querySelectorAll('input')).filter((el) => {
        if (el.disabled || el.readOnly) return false;
        if (excludedTypes.has((el.type || 'text').toLowerCase())) return false;
        return isVisible(el);
    });

    if (inputs.length === 0) return false;

    document.querySelectorAll('[data-nexa-target="password-input"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    let chosen = inputs.find((el) => (el.type || '').toLowerCase() === 'password');
    if (!chosen) {
        chosen = inputs.find((el) => {
            const hint = [
                el.getAttribute('name') || '',
                el.getAttribute('placeholder') || '',
                el.getAttribute('aria-label') || '',
                el.getAttribute('autocomplete') || '',
                el.id || '',
            ].join(' ').toLowerCase();
            return /pass|pwd/.test(hint);
        });
    }

    if (!chosen) return false;
    chosen.setAttribute('data-nexa-target', 'password-input');
    return true;
})()
"""

FIND_SAVE_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="save-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label === 'save') {
            el.setAttribute('data-nexa-target', 'save-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_I_AGREE_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="i-agree-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label === 'i agree') {
            el.setAttribute('data-nexa-target', 'i-agree-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_SMS_OPTION_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="sms-option"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const candidates = Array.from(
        document.querySelectorAll('label, [role="radio"], [role="button"], button, div, span')
    );

    for (const el of candidates) {
        if (!isVisible(el)) continue;
        const text = (el.innerText || el.textContent || '').replace(/\s+/g, ' ').trim().toLowerCase();
        if (text === 'send code via sms' || text === 'sms') {
            const clickable = el.closest('label, [role="radio"], [role="button"], button') || el;
            clickable.setAttribute('data-nexa-target', 'sms-option');
            return true;
        }
    }
    return false;
})()
"""

FIND_CONTINUE_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="continue-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label === 'continue') {
            el.setAttribute('data-nexa-target', 'continue-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_RECEIVE_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="receive-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label.length > 0 && label.length <= 80 && /\breceive\b/.test(label)) {
            el.setAttribute('data-nexa-target', 'receive-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_RESEND_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="resend-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a, label, div, span')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label.length > 0 && label.length <= 80 && (label === 'resend' || /^resend\b/.test(label))) {
            const clickable = el.closest('button, [role="button"], a, label') || el;
            clickable.setAttribute('data-nexa-target', 'resend-btn');
            return true;
        }
    }
    return false;
})()
"""

FIND_NEXT_BUTTON_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    document.querySelectorAll('[data-nexa-target="next-btn"]').forEach((el) => {
        el.removeAttribute('data-nexa-target');
    });

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    for (const el of controls) {
        if (!isVisible(el) || el.disabled) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();
        if (label === 'next') {
            el.setAttribute('data-nexa-target', 'next-btn');
            return true;
        }
    }
    return false;
})()
"""

CHECK_RESULT_PAGE_JS = r"""
(() => {
    const isVisible = (el) => {
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {
            return false;
        }
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    };

    const controls = Array.from(
        document.querySelectorAll('button, input[type="submit"], input[type="button"], [role="button"], a')
    );

    let hasCreateNewAccount = false;
    let hasSearchButton = false;

    for (const el of controls) {
        if (!isVisible(el)) continue;
        const label = (el.tagName === 'INPUT' ? el.value : el.innerText || el.textContent || '')
            .replace(/\s+/g, ' ')
            .trim()
            .toLowerCase();

        if (label === 'create new account') {
            hasCreateNewAccount = true;
        } else if (label === 'search') {
            hasSearchButton = true;
        }
    }

    return {
        hasCreateNewAccount,
        hasSearchButton,
        readyState: document.readyState || '',
        url: window.location.href || ''
    };
})()
"""

UA_LOCK = threading.Lock()


def build_set_dob_js(day: int, month: int, year: int) -> str:
    iso_val = f"{year:04d}-{month:02d}-{day:02d}"
    dmy_val = f"{day:02d}/{month:02d}/{year:04d}"
    return f"""
(() => {{
    const el = document.querySelector('[data-nexa-target="dob-input"]');
    if (!el) return false;
    const targetVal = (el.type || '').toLowerCase() === 'date' ? '{iso_val}' : '{dmy_val}';
    el.focus();
    const proto = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value');
    if (proto && proto.set) {{
        proto.set.call(el, targetVal);
    }} else {{
        el.value = targetVal;
    }}
    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
    el.dispatchEvent(new Event('change', {{ bubbles: true }}));
    el.blur();
    return true;
}})()
"""


def build_find_gender_option_js(gender: str) -> str:
    target = gender.strip().lower()
    return f"""
(() => {{
    const isVisible = (el) => {{
        if (!el) return false;
        const style = window.getComputedStyle(el);
        if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {{
            return false;
        }}
        const rect = el.getBoundingClientRect();
        return rect.width > 0 && rect.height > 0;
    }};

    document.querySelectorAll('[data-nexa-target="gender-option"]').forEach((el) => {{
        el.removeAttribute('data-nexa-target');
    }});

    const candidates = Array.from(
        document.querySelectorAll('label, [role="radio"], [role="button"], button, div, span')
    );

    for (const el of candidates) {{
        if (!isVisible(el)) continue;
        const text = (el.innerText || el.textContent || '').replace(/\\s+/g, ' ').trim().toLowerCase();
        if (text === '{target}') {{
            const clickable = el.closest('label, [role="radio"], [role="button"], button') || el;
            clickable.setAttribute('data-nexa-target', 'gender-option');
            return true;
        }}
    }}
    return false;
}})()
"""


def log_terminal(message: str) -> None:
    print(message, flush=True)


def normalize_url(raw_url: str, field_name: str = "URL") -> str:
    url = raw_url.strip()
    if not url:
        raise ValueError(f"Please enter {field_name}.")
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    return url


def parse_action_time_range(raw_range: str) -> tuple[int, int]:
    text = raw_range.strip().lower().replace("ms", "").strip()
    parts = [p.strip() for p in text.split("-") if p.strip()]
    if len(parts) != 2:
        raise ValueError("Action Time must be in 'min-max' format, e.g. 400-1500.")
    min_ms, max_ms = int(parts[0]), int(parts[1])
    if min_ms < 0 or max_ms < 0:
        raise ValueError("Action Time values cannot be negative.")
    if min_ms > max_ms:
        raise ValueError("Minimum Action Time cannot be greater than maximum.")
    return min_ms, max_ms


def parse_positive_int(raw_value: str, field_name: str) -> int:
    text = raw_value.strip()
    if not text.isdigit() or int(text) < 1:
        raise ValueError(f"{field_name} must be a whole number of at least 1.")
    return int(text)


def apply_user_agent(client: NexaBrowser, ua_string: str, ua_label: str, log_prefix: str) -> bool:
    """Apply a custom User-Agent string using NexaBrowser v1.7.8 user_agent.add/apply API."""
    ua = ua_string.strip()
    if not ua:
        return False

    try:
        with UA_LOCK:
            ua_id = ""
            for item in client.user_agent.list():
                if isinstance(item, dict):
                    val = str(item.get("value") or item.get("user_agent") or "").strip()
                    if val == ua:
                        ua_id = str(item.get("id") or "")
                        break
            if not ua_id:
                added = client.user_agent.add(ua_label, ua)
                if isinstance(added, dict):
                    ua_id = str(added.get("id") or "")
                if not ua_id:
                    for item in client.user_agent.list():
                        if isinstance(item, dict) and str(item.get("value") or "").strip() == ua:
                            ua_id = str(item.get("id") or "")
                            break

        if ua_id:
            client.user_agent.apply(ua_id)
            log_terminal(f"{log_prefix} Applied {ua_label}: {ua[:60]}...")
            return True
    except Exception as exc:
        log_terminal(f"{log_prefix} Failed to apply {ua_label}: {exc}")
    return False


def extract_top_number(entries: list[Any]) -> str:
    if not entries:
        raise RuntimeError("Number Extension list is empty.")

    first = entries[0]
    if isinstance(first, dict):
        for key in ("value", "number", "text", "item"):
            val = first.get(key)
            if val is not None and str(val).strip():
                return str(val).strip()
        raise RuntimeError(f"Unsupported Number Extension entry format: {first!r}")

    value = str(first).strip()
    if not value:
        raise RuntimeError("Top Number Extension entry is empty.")
    return value


def get_password_from_extension(browser: NexaBrowser) -> str:
    """Read the decrypted shared password text from NexaBrowser's Password extension."""
    val = browser.password.read()
    if val is None or not str(val).strip():
        raise RuntimeError("Password extension is empty.")
    return str(val).strip()


def _extract_lucky_value_and_status(entry: Any) -> tuple[str, str]:
    """Return (number_value, status_upper) for a Lucky Numbers entry."""
    if isinstance(entry, dict):
        val = ""
        for key in ("value", "number", "text", "item"):
            v = entry.get(key)
            if v is not None and str(v).strip():
                val = str(v).strip()
                break
        status = "N"
        for key in ("status", "state", "flag", "mark"):
            s = entry.get(key)
            if s is not None and str(s).strip():
                status = str(s).strip().upper()
                break
        return val, status
    return str(entry).strip(), "N"


def claim_next_lucky_number(
    browser: NexaBrowser,
    stop_event: threading.Event,
    lucky_claim_lock: threading.Lock,
    log_prefix: str,
) -> Optional[str]:
    """Claim the topmost 'N'-state number from Lucky Numbers and switch it to 'U'.

    Skips 'U' and 'F' entries. Waits until a new 'N'-state number is added.
    """
    waited_logged = False
    while not stop_event.is_set():
        with lucky_claim_lock:
            if stop_event.is_set():
                return None
            try:
                entries = browser.lucky_numbers.list()
            except Exception as exc:
                log_terminal(f"{log_prefix} Error reading Lucky Numbers: {exc}")
                entries = []

            for idx, entry in enumerate(entries):
                val, status = _extract_lucky_value_and_status(entry)
                if not val:
                    continue
                if status == "N":
                    browser.lucky_numbers.set_status(idx, "U")
                    log_terminal(
                        f"{log_prefix} Claimed Lucky Number #{idx + 1} ('{val}') -> Status N to U."
                    )
                    return val

        if not waited_logged:
            log_terminal(f"{log_prefix} No 'N' state number available in Lucky Numbers. Waiting...")
            waited_logged = True

        if sleep_interruptible(1.0, stop_event):
            return None

    return None


def extract_profile_id(profile_result: Any) -> str:
    if isinstance(profile_result, dict):
        for key in ("id", "profile_id"):
            val = profile_result.get(key)
            if val:
                return str(val)
        nested = profile_result.get("profile")
        if isinstance(nested, dict):
            for key in ("id", "profile_id"):
                val = nested.get(key)
                if val:
                    return str(val)
    return ""


def sleep_interruptible(seconds: float, stop_event: threading.Event) -> bool:
    """Sleep for `seconds` unless stopped. Returns True if stopped early."""
    return stop_event.wait(timeout=max(0.0, seconds))


def _list_visible_windows() -> set[int]:
    if not hasattr(ctypes, "windll"):
        return set()
    user32 = ctypes.windll.user32
    hwnds: set[int] = set()

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def enum_proc(hwnd: int, _lparam: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            ex_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            if not (ex_style & WS_EX_TOOLWINDOW):
                rect = wintypes.RECT()
                if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                    if (rect.right - rect.left) >= 150 and (rect.bottom - rect.top) >= 150:
                        hwnds.add(hwnd)
        return True

    user32.EnumWindows(enum_proc, 0)
    return hwnds


def _get_window_title(hwnd: int) -> str:
    user32 = ctypes.windll.user32
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def _wait_for_new_window(
    before_hwnds: set[int],
    profile_name: str,
    stop_event: threading.Event,
    timeout: float = 5.0,
) -> Optional[int]:
    if not hasattr(ctypes, "windll"):
        return None
    deadline = time.monotonic() + timeout
    name_lower = profile_name.casefold()

    while not stop_event.is_set() and time.monotonic() < deadline:
        current_hwnds = _list_visible_windows()
        new_hwnds = current_hwnds - before_hwnds
        if new_hwnds:
            for hwnd in new_hwnds:
                title = _get_window_title(hwnd).casefold()
                if name_lower in title or "nexabrowser" in title:
                    return hwnd
            return next(iter(new_hwnds))
        if sleep_interruptible(0.1, stop_event):
            return None
    return None


def position_window_in_layout(
    hwnd: int,
    slot_index: int,
    is_sub: bool = False,
    sub_enabled: bool = False,
    gap: int = GRID_GAP_PX,
) -> tuple[int, int, int, int]:
    """Arrange windows cleanly across 3 columns:
    - Sub Profile OFF: 3-column cascade across full screen height.
    - Sub Profile ON:  3-column, 2-row cascade:
        * Top Row (~2/3 height): Main Profiles.
        * Bottom Row (~1/3 compact height): Sub Profiles.
    """
    user32 = ctypes.windll.user32
    if user32.IsZoomed(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)

    work_area = wintypes.RECT()
    user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work_area), 0)
    work_x = work_area.left
    work_y = work_area.top
    work_w = max(600, work_area.right - work_area.left)
    work_h = max(400, work_area.bottom - work_area.top)

    col = slot_index % 3
    depth = slot_index // 3

    col_w = (work_w - 4 * gap) // 3
    cascade_x_step = 10
    max_cascade_steps = 4
    step = depth % max_cascade_steps

    win_w = max(240, col_w - cascade_x_step * (max_cascade_steps - 1))
    base_x = work_x + gap + col * (col_w + gap)
    x = base_x + step * cascade_x_step

    if not sub_enabled:
        cascade_y_step = 26
        win_h = max(320, work_h - 2 * gap - cascade_y_step * (max_cascade_steps - 1))
        y = work_y + gap + step * cascade_y_step
    else:
        usable_h = work_h - 3 * gap
        top_zone_h = int(usable_h * 0.65)
        bottom_zone_h = usable_h - top_zone_h

        if not is_sub:
            cascade_y_step = 18
            win_h = max(260, top_zone_h - cascade_y_step * (max_cascade_steps - 1))
            y = work_y + gap + step * cascade_y_step
        else:
            cascade_y_step = 12
            win_h = max(160, bottom_zone_h - cascade_y_step * (max_cascade_steps - 1))
            y = work_y + 2 * gap + top_zone_h + step * cascade_y_step

    max_x = max(work_x, work_area.right - win_w)
    max_y = max(work_y, work_area.bottom - win_h)
    x = min(x, max_x)
    y = min(y, max_y)

    user32.SetWindowPos(
        hwnd,
        0,
        int(x),
        int(y),
        int(win_w),
        int(win_h),
        SWP_NOZORDER | SWP_NOACTIVATE,
    )
    return int(x), int(y), int(win_w), int(win_h)


def wait_until(
    predicate: Callable[[], bool],
    stop_event: threading.Event,
    timeout: float = 30.0,
    interval: float = 0.25,
) -> bool:
    deadline = time.monotonic() + timeout
    while not stop_event.is_set() and time.monotonic() < deadline:
        try:
            if predicate():
                return True
        except Exception:
            pass
        if sleep_interruptible(interval, stop_event):
            return False
    return False


def wait_action_time(
    min_ms: int,
    max_ms: int,
    stop_event: threading.Event,
    action_desc: str,
    log_prefix: str = "[Profile 1]",
) -> bool:
    """Wait a random Action Time before performing an action. Returns False if stopped."""
    delay_ms = random.randint(min_ms, max_ms)
    log_terminal(f"{log_prefix} Waiting {delay_ms} ms before {action_desc}...")
    return not sleep_interruptible(delay_ms / 1000.0, stop_event)


def dismiss_allow_all_if_present(
    client: NexaBrowser,
    min_ms: int,
    max_ms: int,
    stop_event: threading.Event,
    log_prefix: str,
) -> bool:
    """If an 'Allow all...' button is currently visible, wait Action Time and click it.

    Returns True if 'Allow all' was found and clicked, False otherwise.
    """
    try:
        if not bool(client.evaluate(FIND_ALLOW_ALL_BUTTON_JS)):
            return False
    except Exception:
        return False

    log_terminal(f"{log_prefix} 'Allow all' button detected.")
    if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Allow all'", log_prefix):
        return False

    try:
        client.click('[data-nexa-target="allow-all-btn"]')
    except Exception:
        try:
            client.evaluate(CLICK_ALLOW_ALL_FALLBACK_JS)
        except Exception:
            return False

    log_terminal(f"{log_prefix} Clicked 'Allow all'.")
    sleep_interruptible(0.7, stop_event)
    return True


def wait_for_target_handling_allow_all(
    client: NexaBrowser,
    target_js: str,
    min_ms: int,
    max_ms: int,
    stop_event: threading.Event,
    log_prefix: str,
    timeout: float = 30.0,
    settle_sec: float = 1.2,
    interval: float = 0.25,
) -> bool:
    """Wait for `target_js` to appear while handling late-appearing 'Allow all...' popups.

    1. Continuously checks for 'Allow all...' and clicks it if present.
    2. Once `target_js` is found, waits a short `settle_sec` window (polling for 'Allow all')
       in case the 'Allow all' overlay pops up right after initial page render.
    3. If 'Allow all' appears during the settle window, clicks it and re-confirms `target_js`.
    """
    deadline = time.monotonic() + timeout
    target_seen_at: Optional[float] = None

    while not stop_event.is_set() and time.monotonic() < deadline:
        if dismiss_allow_all_if_present(client, min_ms, max_ms, stop_event, log_prefix):
            target_seen_at = None
            continue

        try:
            found = bool(client.evaluate(target_js))
        except Exception:
            found = False

        if found:
            if target_seen_at is None:
                target_seen_at = time.monotonic()
            elif (time.monotonic() - target_seen_at) >= settle_sec:
                # Final re-mark of target right before returning
                try:
                    return bool(client.evaluate(target_js))
                except Exception:
                    return True
        else:
            target_seen_at = None

        if sleep_interruptible(interval, stop_event):
            return False

    return False


def navigate_with_retry(
    browser: NexaBrowser,
    url: str,
    stop_event: threading.Event,
    check_input_ready: bool = True,
    max_attempts: int = 4,
    log_prefix: str = "[Profile 1]",
) -> str:
    """Navigate to `url` with retry handling for transient WebView2 navigation errors."""
    last_error: Optional[Exception] = None

    for attempt in range(1, max_attempts + 1):
        if stop_event.is_set():
            return ""

        try:
            if attempt > 1:
                try:
                    browser.browser.stop()
                except Exception:
                    pass
                if sleep_interruptible(0.5, stop_event):
                    return ""

            return browser.navigate(url)
        except NexaAutomationError as exc:
            last_error = exc
            log_terminal(f"{log_prefix} Navigation warning (attempt {attempt}/{max_attempts}): {exc}")

            if sleep_interruptible(1.0, stop_event):
                return ""
            if check_input_ready:
                try:
                    if bool(browser.evaluate(FIND_INPUT_JS)) or bool(browser.evaluate(FIND_ALLOW_ALL_BUTTON_JS)):
                        current = browser.url()
                        log_terminal(f"{log_prefix} Page ready despite warning: {current}")
                        return current
                except Exception:
                    pass

            if attempt < max_attempts:
                retry_wait = 1.5 * attempt
                log_terminal(f"{log_prefix} Retrying navigation in {retry_wait:.1f}s...")
                if sleep_interruptible(retry_wait, stop_event):
                    return ""

    raise RuntimeError(f"Failed to load URL after {max_attempts} attempts: {last_error}")


def detect_create_new_account(
    browser: NexaBrowser,
    previous_url: str,
    stop_event: threading.Event,
    max_wait_sec: float = 8.0,
    settle_grace_sec: float = 1.5,
) -> bool:
    """Detect whether 'Create new account' appears on the result page."""
    deadline = time.monotonic() + max_wait_sec
    settled_since: Optional[float] = None

    while not stop_event.is_set() and time.monotonic() < deadline:
        try:
            state = browser.evaluate(CHECK_RESULT_PAGE_JS)
        except Exception:
            if sleep_interruptible(0.25, stop_event):
                return False
            continue

        if isinstance(state, dict):
            if state.get("hasCreateNewAccount"):
                return True

            current_url = str(state.get("url") or "")
            ready = state.get("readyState") == "complete"
            left_search_screen = (current_url != previous_url) or (not state.get("hasSearchButton"))

            if ready and left_search_screen:
                if settled_since is None:
                    settled_since = time.monotonic()
                elif (time.monotonic() - settled_since) >= settle_grace_sec:
                    return False
            else:
                settled_since = None

        if sleep_interruptible(0.25, stop_event):
            return False

    return False


def _sub_click_another_sms_continue(
    sub_client: NexaBrowser,
    min_ms: int,
    max_ms: int,
    stop_event: threading.Event,
    step_label: str,
    sub_prefix: str,
) -> bool:
    """Run one cycle of: click 'another' -> select 'SMS' -> click 'Continue'."""
    log_terminal(f"{sub_prefix} {step_label} Waiting for 'another' button...")
    another_found = wait_until(
        lambda: bool(sub_client.evaluate(FIND_ANOTHER_BUTTON_JS)),
        stop_event=stop_event,
        timeout=30.0,
    )
    if stop_event.is_set() or not another_found:
        if not another_found:
            log_terminal(f"{sub_prefix} {step_label} 'another' button not found within timeout.")
        return False

    if not wait_action_time(min_ms, max_ms, stop_event, f"clicking 'another' {step_label}", sub_prefix):
        return False
    sub_client.click('[data-nexa-target="another-btn"]')
    log_terminal(f"{sub_prefix} {step_label} Clicked 'another'.")

    log_terminal(f"{sub_prefix} {step_label} Waiting for 'SMS' option...")
    sms_found = wait_until(
        lambda: bool(sub_client.evaluate(FIND_SUB_SMS_OPTION_JS)),
        stop_event=stop_event,
        timeout=30.0,
    )
    if stop_event.is_set() or not sms_found:
        if not sms_found:
            log_terminal(f"{sub_prefix} {step_label} 'SMS' option not found within timeout.")
        return False

    if not wait_action_time(min_ms, max_ms, stop_event, f"selecting 'SMS' {step_label}", sub_prefix):
        return False
    sub_client.click('[data-nexa-target="sub-sms-option"]')
    log_terminal(f"{sub_prefix} {step_label} Selected 'SMS' option.")

    log_terminal(f"{sub_prefix} {step_label} Waiting for 'Continue' button...")
    cont_found = wait_until(
        lambda: bool(sub_client.evaluate(FIND_CONTINUE_BUTTON_JS)),
        stop_event=stop_event,
        timeout=30.0,
    )
    if stop_event.is_set() or not cont_found:
        if not cont_found:
            log_terminal(f"{sub_prefix} {step_label} 'Continue' button not found within timeout.")
        return False

    if not wait_action_time(min_ms, max_ms, stop_event, f"clicking 'Continue' {step_label}", sub_prefix):
        return False
    try:
        sub_client.click_text("Continue")
    except NexaAutomationError:
        sub_client.click('[data-nexa-target="continue-btn"]')
    log_terminal(f"{sub_prefix} {step_label} Clicked 'Continue'.")
    return True


def run_sub_profile_step(
    browser: NexaBrowser,
    parent_profile_id: str,
    parent_name: str,
    task_index: int,
    first_url: str,
    ua1: str,
    claimed_number: Optional[str],
    min_ms: int,
    max_ms: int,
    resend_sub_count: int,
    stop_event: threading.Event,
    profile_create_lock: threading.Lock,
    log_prefix: str,
) -> None:
    """Open Sub Profile in Bottom Row (3-column compact cascade), apply UA-1, load 1st Link,
    handle 'Allow all' if present, search claimed_number, run initial another->SMS->Continue,
    then loop `resend_sub_count` more times.
    """
    if stop_event.is_set() or not parent_profile_id:
        return

    with profile_create_lock:
        if stop_event.is_set():
            return
        before_hwnds = _list_visible_windows()
        log_terminal(f"{log_prefix} Creating Sub Profile for '{parent_name}'...")
        sub_opened = browser.profiles.create_sub(parent_profile_id, wait=True)
        sub_window_id = sub_opened.get("window_id") if isinstance(sub_opened, dict) else None
        sub_name = (
            sub_opened.get("name")
            if isinstance(sub_opened, dict) and sub_opened.get("name")
            else f"Sub {parent_name}"
        )

        new_hwnd = _wait_for_new_window(before_hwnds, str(sub_name), stop_event, timeout=5.0)
        if new_hwnd:
            try:
                pos_x, pos_y, w, h = position_window_in_layout(
                    new_hwnd, task_index - 1, is_sub=True, sub_enabled=True, gap=GRID_GAP_PX
                )
                log_terminal(
                    f"{log_prefix} ({sub_name}) Positioned Sub Profile at ({pos_x}, {pos_y}) [{w}x{h}]."
                )
            except Exception as exc:
                log_terminal(f"{log_prefix} ({sub_name}) Sub Profile positioning skipped: {exc}")

    if sub_window_id and not stop_event.is_set():
        sub_prefix = f"{log_prefix} [{sub_name}]"
        try:
            sub_client = browser.for_window(sub_window_id)
            if ua1.strip():
                apply_user_agent(sub_client, ua1, "UA-1", sub_prefix)

            log_terminal(f"{sub_prefix} Loading 1st Link: {first_url}")
            navigate_with_retry(
                sub_client,
                first_url,
                stop_event,
                check_input_ready=True,
                log_prefix=sub_prefix,
            )
            if stop_event.is_set():
                return

            if not claimed_number:
                log_terminal(f"{sub_prefix} No claimed Lucky Number from Main Profile. Skipping search steps.")
                return

            log_terminal(f"{sub_prefix} Waiting for input box below 'Enter your' (or 'Allow all')...")
            input_found = wait_for_target_handling_allow_all(
                client=sub_client,
                target_js=FIND_INPUT_JS,
                min_ms=min_ms,
                max_ms=max_ms,
                stop_event=stop_event,
                log_prefix=sub_prefix,
                timeout=30.0,
            )
            if stop_event.is_set() or not input_found:
                if not input_found:
                    log_terminal(f"{sub_prefix} Input box below 'Enter your' not found within timeout.")
                return

            if not wait_action_time(min_ms, max_ms, stop_event, f"filling '{claimed_number}'", sub_prefix):
                return
            if dismiss_allow_all_if_present(sub_client, min_ms, max_ms, stop_event, sub_prefix):
                if not wait_for_target_handling_allow_all(
                    client=sub_client,
                    target_js=FIND_INPUT_JS,
                    min_ms=min_ms,
                    max_ms=max_ms,
                    stop_event=stop_event,
                    log_prefix=sub_prefix,
                    timeout=30.0,
                ):
                    return
            sub_client.fill('[data-nexa-target="number-input"]', claimed_number)
            log_terminal(f"{sub_prefix} Filled Lucky Number='{claimed_number}'.")

            log_terminal(f"{sub_prefix} Waiting for 'Search' button...")
            search_found = wait_until(
                lambda: bool(sub_client.evaluate(FIND_SEARCH_BUTTON_JS)),
                stop_event=stop_event,
                timeout=30.0,
            )
            if stop_event.is_set() or not search_found:
                if not search_found:
                    log_terminal(f"{sub_prefix} 'Search' button not found within timeout.")
                return

            if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Search'", sub_prefix):
                return
            try:
                sub_client.click_text("Search")
            except NexaAutomationError:
                sub_client.click('[data-nexa-target="search-btn"]')
            log_terminal(f"{sub_prefix} Clicked 'Search'.")

            # Initial: another -> SMS -> Continue
            if not _sub_click_another_sms_continue(
                sub_client, min_ms, max_ms, stop_event, "[Initial]", sub_prefix
            ):
                return

            # Resend Sub loop: `resend_sub_count` more times (default 3 => 4 total)
            for idx in range(1, resend_sub_count + 1):
                if stop_event.is_set():
                    break
                if not _sub_click_another_sms_continue(
                    sub_client, min_ms, max_ms, stop_event, f"[Resend Sub {idx}/{resend_sub_count}]", sub_prefix
                ):
                    break

            log_terminal(f"{sub_prefix} Sub Profile task finished.")
        except Exception as exc:
            log_terminal(f"{sub_prefix} Sub Profile error: {exc}")


def run_single_profile_task(
    task_index: int,
    total_profiles: int,
    first_url: str,
    second_url: str,
    min_ms: int,
    max_ms: int,
    resend_count: int,
    resend_sub_count: int,
    ua1: str,
    ua2: str,
    sub_profile_enabled: bool,
    stop_event: threading.Event,
    profile_create_lock: threading.Lock,
    lucky_claim_lock: threading.Lock,
) -> dict:
    """Create one new profile, run its 2nd Link flow, and optionally run its Sub Profile.

    When `sub_profile_enabled` is True, Main Profile + Sub Profile count as one task.
    """
    if stop_event.is_set():
        return {"skipped": True}

    prefix = f"[Task {task_index}/{total_profiles}]"
    browser = NexaBrowser()
    claimed_number: Optional[str] = None

    with profile_create_lock:
        if stop_event.is_set():
            return {"skipped": True}

        existing = {str(item.get("name", "")).casefold() for item in browser.profiles.list()}
        number = len(existing) + 1
        name = f"Profile {number}"
        while name.casefold() in existing:
            number += 1
            name = f"Profile {number}"

        before_hwnds = _list_visible_windows()
        initial_url = "" if ua2.strip() else second_url
        log_terminal(f"{prefix} Creating '{name}'...")
        opened = browser.profiles.create(name, open=True, url=initial_url)
        profile_id = extract_profile_id(opened)
        window_id = opened.get("window_id") if isinstance(opened, dict) else None

        new_hwnd = _wait_for_new_window(before_hwnds, name, stop_event, timeout=5.0)
        if new_hwnd:
            try:
                pos_x, pos_y, w, h = position_window_in_layout(
                    new_hwnd,
                    task_index - 1,
                    is_sub=False,
                    sub_enabled=sub_profile_enabled,
                    gap=GRID_GAP_PX,
                )
                log_terminal(f"{prefix} ({name}) Positioned Main Profile at ({pos_x}, {pos_y}) [{w}x{h}].")
            except Exception as exc:
                log_terminal(f"{prefix} ({name}) Positioning skipped: {exc}")

    log_prefix = f"{prefix} ({name})"

    if window_id and not stop_event.is_set():
        try:
            profile_client = browser.for_window(window_id)
            if ua2.strip():
                apply_user_agent(profile_client, ua2, "UA-2", log_prefix)
                log_terminal(f"{log_prefix} Opening 2nd Link with UA-2: {second_url}")
                navigate_with_retry(
                    profile_client,
                    second_url,
                    stop_event,
                    check_input_ready=False,
                    log_prefix=log_prefix,
                )
            else:
                current = profile_client.url() or ""
                if not current or current.startswith("about:"):
                    navigate_with_retry(
                        profile_client,
                        second_url,
                        stop_event,
                        check_input_ready=False,
                        log_prefix=log_prefix,
                    )

            log_terminal(f"{log_prefix} Waiting for 'Get Started' button (or 'Allow all')...")
            btn_found = wait_for_target_handling_allow_all(
                client=profile_client,
                target_js=FIND_GET_STARTED_BUTTON_JS,
                min_ms=min_ms,
                max_ms=max_ms,
                stop_event=stop_event,
                log_prefix=log_prefix,
                timeout=30.0,
            )
            if not stop_event.is_set():
                if btn_found:
                    if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Get Started'", log_prefix):
                        return {"profile_id": profile_id, "window_id": window_id, "name": name}
                    if dismiss_allow_all_if_present(profile_client, min_ms, max_ms, stop_event, log_prefix):
                        if not wait_for_target_handling_allow_all(
                            client=profile_client,
                            target_js=FIND_GET_STARTED_BUTTON_JS,
                            min_ms=min_ms,
                            max_ms=max_ms,
                            stop_event=stop_event,
                            log_prefix=log_prefix,
                            timeout=30.0,
                        ):
                            return {"profile_id": profile_id, "window_id": window_id, "name": name}
                    try:
                        profile_client.click_text("Get Started")
                    except NexaAutomationError:
                        profile_client.click('[data-nexa-target="get-started-btn"]')
                    log_terminal(f"{log_prefix} Clicked 'Get Started'.")

                    log_terminal(f"{log_prefix} Waiting for 'First name' and 'Surname' fields...")
                    names_found = wait_until(
                        lambda: bool(profile_client.evaluate(FIND_NAME_FIELDS_JS)),
                        stop_event=stop_event,
                        timeout=30.0,
                    )
                    if not stop_event.is_set():
                        if names_found:
                            first_name = random.choice(FIRST_NAMES)
                            surname = random.choice(SURNAMES)

                            if not wait_action_time(min_ms, max_ms, stop_event, "filling 'First name'", log_prefix):
                                return {"profile_id": profile_id, "window_id": window_id, "name": name}
                            profile_client.fill('[data-nexa-target="first-name-input"]', first_name)

                            if not wait_action_time(min_ms, max_ms, stop_event, "filling 'Surname'", log_prefix):
                                return {"profile_id": profile_id, "window_id": window_id, "name": name}
                            profile_client.fill('[data-nexa-target="surname-input"]', surname)
                            log_terminal(
                                f"{log_prefix} Filled First name='{first_name}', Surname='{surname}'."
                            )

                            next_found = wait_until(
                                lambda: bool(profile_client.evaluate(FIND_NEXT_BUTTON_JS)),
                                stop_event=stop_event,
                                timeout=30.0,
                            )
                            if not stop_event.is_set():
                                if next_found:
                                    if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Next'", log_prefix):
                                        return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                    try:
                                        profile_client.click_text("Next")
                                    except NexaAutomationError:
                                        profile_client.click('[data-nexa-target="next-btn"]')
                                    log_terminal(f"{log_prefix} Clicked 'Next'.")

                                    log_terminal(f"{log_prefix} Waiting for Date of Birth field...")
                                    dob_found = wait_until(
                                        lambda: bool(profile_client.evaluate(FIND_DOB_INPUT_JS)),
                                        stop_event=stop_event,
                                        timeout=30.0,
                                    )
                                    if not stop_event.is_set():
                                        if dob_found:
                                            day = random.randint(1, 28)
                                            month = random.randint(1, 12)
                                            year = random.randint(1991, 2000)

                                            if not wait_action_time(min_ms, max_ms, stop_event, "setting Date of Birth", log_prefix):
                                                return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                            profile_client.evaluate(build_set_dob_js(day, month, year))
                                            log_terminal(
                                                f"{log_prefix} Set DOB='{day:02d}/{month:02d}/{year:04d}'."
                                            )

                                            dob_next_found = wait_until(
                                                lambda: bool(profile_client.evaluate(FIND_NEXT_BUTTON_JS)),
                                                stop_event=stop_event,
                                                timeout=30.0,
                                            )
                                            if not stop_event.is_set():
                                                if dob_next_found:
                                                    if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Next' on DOB page", log_prefix):
                                                        return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                    try:
                                                        profile_client.click_text("Next")
                                                    except NexaAutomationError:
                                                        profile_client.click('[data-nexa-target="next-btn"]')
                                                    log_terminal(f"{log_prefix} Clicked 'Next' on DOB page.")

                                                    chosen_gender = random.choice(["Female", "Male"])
                                                    log_terminal(
                                                        f"{log_prefix} Waiting for Gender options (selecting '{chosen_gender}')..."
                                                    )
                                                    gender_found = wait_until(
                                                        lambda: bool(
                                                            profile_client.evaluate(
                                                                build_find_gender_option_js(chosen_gender)
                                                            )
                                                        ),
                                                        stop_event=stop_event,
                                                        timeout=30.0,
                                                    )
                                                    if not stop_event.is_set():
                                                        if gender_found:
                                                            if not wait_action_time(min_ms, max_ms, stop_event, f"selecting '{chosen_gender}'", log_prefix):
                                                                return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                            try:
                                                                profile_client.click(
                                                                    '[data-nexa-target="gender-option"]'
                                                                )
                                                            except NexaAutomationError:
                                                                profile_client.click_text(chosen_gender)
                                                            log_terminal(
                                                                f"{log_prefix} Selected Gender='{chosen_gender}'."
                                                            )

                                                            gender_next_found = wait_until(
                                                                lambda: bool(
                                                                    profile_client.evaluate(FIND_NEXT_BUTTON_JS)
                                                                ),
                                                                stop_event=stop_event,
                                                                timeout=30.0,
                                                            )
                                                            if not stop_event.is_set():
                                                                if gender_next_found:
                                                                    if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Next' on Gender page", log_prefix):
                                                                        return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                    try:
                                                                        profile_client.click_text("Next")
                                                                    except NexaAutomationError:
                                                                        profile_client.click(
                                                                            '[data-nexa-target="next-btn"]'
                                                                        )
                                                                    log_terminal(
                                                                        f"{log_prefix} Clicked 'Next' on Gender page."
                                                                    )

                                                                    log_terminal(
                                                                        f"{log_prefix} Waiting for number input field..."
                                                                    )
                                                                    lucky_field_found = wait_until(
                                                                        lambda: bool(
                                                                            profile_client.evaluate(
                                                                                FIND_LUCKY_FIELD_INPUT_JS
                                                                            )
                                                                        ),
                                                                        stop_event=stop_event,
                                                                        timeout=30.0,
                                                                    )
                                                                    if not stop_event.is_set():
                                                                        if lucky_field_found:
                                                                            claimed_number = claim_next_lucky_number(
                                                                                browser=browser,
                                                                                stop_event=stop_event,
                                                                                lucky_claim_lock=lucky_claim_lock,
                                                                                log_prefix=log_prefix,
                                                                            )
                                                                            if claimed_number and not stop_event.is_set():
                                                                                if not wait_action_time(min_ms, max_ms, stop_event, "filling Lucky Number", log_prefix):
                                                                                    return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                profile_client.fill(
                                                                                    '[data-nexa-target="lucky-number-input"]',
                                                                                    claimed_number,
                                                                                )
                                                                                log_terminal(
                                                                                    f"{log_prefix} Filled Lucky Number='{claimed_number}'."
                                                                                )

                                                                                num_next_found = wait_until(
                                                                                    lambda: bool(
                                                                                        profile_client.evaluate(
                                                                                            FIND_NEXT_BUTTON_JS
                                                                                        )
                                                                                    ),
                                                                                    stop_event=stop_event,
                                                                                    timeout=30.0,
                                                                                )
                                                                                if not stop_event.is_set():
                                                                                    if num_next_found:
                                                                                        if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Next' on Lucky Number page", log_prefix):
                                                                                            return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                        try:
                                                                                            profile_client.click_text("Next")
                                                                                        except NexaAutomationError:
                                                                                            profile_client.click(
                                                                                                '[data-nexa-target="next-btn"]'
                                                                                            )
                                                                                        log_terminal(
                                                                                            f"{log_prefix} Clicked 'Next' on Lucky Number page."
                                                                                        )

                                                                                        log_terminal(
                                                                                            f"{log_prefix} Waiting for Password field..."
                                                                                        )
                                                                                        pwd_found = wait_until(
                                                                                            lambda: bool(
                                                                                                profile_client.evaluate(
                                                                                                    FIND_PASSWORD_INPUT_JS
                                                                                                )
                                                                                            ),
                                                                                            stop_event=stop_event,
                                                                                            timeout=30.0,
                                                                                        )
                                                                                        if not stop_event.is_set():
                                                                                            if pwd_found:
                                                                                                password_text = get_password_from_extension(
                                                                                                    browser
                                                                                                )
                                                                                                if not wait_action_time(min_ms, max_ms, stop_event, "filling Password", log_prefix):
                                                                                                    return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                                profile_client.fill(
                                                                                                    '[data-nexa-target="password-input"]',
                                                                                                    password_text,
                                                                                                )
                                                                                                log_terminal(
                                                                                                    f"{log_prefix} Filled Password from extension."
                                                                                                )

                                                                                                pwd_next_found = wait_until(
                                                                                                    lambda: bool(
                                                                                                        profile_client.evaluate(
                                                                                                            FIND_NEXT_BUTTON_JS
                                                                                                        )
                                                                                                    ),
                                                                                                    stop_event=stop_event,
                                                                                                    timeout=30.0,
                                                                                                )
                                                                                                if not stop_event.is_set():
                                                                                                    if pwd_next_found:
                                                                                                        if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Next' on Password page", log_prefix):
                                                                                                            return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                                        try:
                                                                                                            profile_client.click_text("Next")
                                                                                                        except NexaAutomationError:
                                                                                                            profile_client.click(
                                                                                                                '[data-nexa-target="next-btn"]'
                                                                                                            )
                                                                                                        log_terminal(
                                                                                                            f"{log_prefix} Clicked 'Next' on Password page."
                                                                                                        )

                                                                                                        log_terminal(
                                                                                                            f"{log_prefix} Waiting for 'Save' button..."
                                                                                                        )
                                                                                                        save_found = wait_until(
                                                                                                            lambda: bool(
                                                                                                                profile_client.evaluate(
                                                                                                                    FIND_SAVE_BUTTON_JS
                                                                                                                )
                                                                                                            ),
                                                                                                            stop_event=stop_event,
                                                                                                            timeout=30.0,
                                                                                                        )
                                                                                                        if not stop_event.is_set():
                                                                                                            if save_found:
                                                                                                                if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Save'", log_prefix):
                                                                                                                    return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                                                try:
                                                                                                                    profile_client.click_text("Save")
                                                                                                                except NexaAutomationError:
                                                                                                                    profile_client.click(
                                                                                                                        '[data-nexa-target="save-btn"]'
                                                                                                                    )
                                                                                                                log_terminal(
                                                                                                                    f"{log_prefix} Clicked 'Save'."
                                                                                                                )

                                                                                                                log_terminal(
                                                                                                                    f"{log_prefix} Waiting for 'I agree' button..."
                                                                                                                )
                                                                                                                agree_found = wait_until(
                                                                                                                    lambda: bool(
                                                                                                                        profile_client.evaluate(
                                                                                                                            FIND_I_AGREE_BUTTON_JS
                                                                                                                        )
                                                                                                                    ),
                                                                                                                    stop_event=stop_event,
                                                                                                                    timeout=30.0,
                                                                                                                )
                                                                                                                if not stop_event.is_set():
                                                                                                                    if agree_found:
                                                                                                                        if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'I agree'", log_prefix):
                                                                                                                            return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                                                        try:
                                                                                                                            profile_client.click_text("I agree")
                                                                                                                        except NexaAutomationError:
                                                                                                                            profile_client.click(
                                                                                                                                '[data-nexa-target="i-agree-btn"]'
                                                                                                                            )
                                                                                                                        log_terminal(
                                                                                                                            f"{log_prefix} Clicked 'I agree'."
                                                                                                                        )

                                                                                                                        log_terminal(
                                                                                                                            f"{log_prefix} Waiting for 'Send code via SMS' option..."
                                                                                                                        )
                                                                                                                        sms_found = wait_until(
                                                                                                                            lambda: bool(
                                                                                                                                profile_client.evaluate(
                                                                                                                                    FIND_SMS_OPTION_JS
                                                                                                                                )
                                                                                                                            ),
                                                                                                                            stop_event=stop_event,
                                                                                                                            timeout=30.0,
                                                                                                                        )
                                                                                                                        if not stop_event.is_set():
                                                                                                                            if sms_found:
                                                                                                                                if not wait_action_time(min_ms, max_ms, stop_event, "selecting 'Send code via SMS'", log_prefix):
                                                                                                                                    return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                                                                try:
                                                                                                                                    profile_client.click(
                                                                                                                                        '[data-nexa-target="sms-option"]'
                                                                                                                                    )
                                                                                                                                except NexaAutomationError:
                                                                                                                                    profile_client.click_text("Send code via SMS")
                                                                                                                                log_terminal(
                                                                                                                                    f"{log_prefix} Selected 'Send code via SMS'."
                                                                                                                                )

                                                                                                                                cont_found = wait_until(
                                                                                                                                    lambda: bool(
                                                                                                                                        profile_client.evaluate(
                                                                                                                                            FIND_CONTINUE_BUTTON_JS
                                                                                                                                        )
                                                                                                                                    ),
                                                                                                                                    stop_event=stop_event,
                                                                                                                                    timeout=30.0,
                                                                                                                                )
                                                                                                                                if not stop_event.is_set():
                                                                                                                                    if cont_found:
                                                                                                                                        if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Continue'", log_prefix):
                                                                                                                                            return {"profile_id": profile_id, "window_id": window_id, "name": name}
                                                                                                                                        try:
                                                                                                                                            profile_client.click_text("Continue")
                                                                                                                                        except NexaAutomationError:
                                                                                                                                            profile_client.click(
                                                                                                                                                '[data-nexa-target="continue-btn"]'
                                                                                                                                            )
                                                                                                                                        log_terminal(
                                                                                                                                            f"{log_prefix} Clicked 'Continue'."
                                                                                                                                        )

                                                                                                                                        for resend_idx in range(1, resend_count + 1):
                                                                                                                                            if stop_event.is_set():
                                                                                                                                                break

                                                                                                                                            log_terminal(
                                                                                                                                                f"{log_prefix} [Resend {resend_idx}/{resend_count}] Waiting for 'receive' button..."
                                                                                                                                            )
                                                                                                                                            recv_found = wait_until(
                                                                                                                                                lambda: bool(
                                                                                                                                                    profile_client.evaluate(
                                                                                                                                                        FIND_RECEIVE_BUTTON_JS
                                                                                                                                                    )
                                                                                                                                                ),
                                                                                                                                                stop_event=stop_event,
                                                                                                                                                timeout=30.0,
                                                                                                                                            )
                                                                                                                                            if stop_event.is_set():
                                                                                                                                                break
                                                                                                                                            if not recv_found:
                                                                                                                                                log_terminal(
                                                                                                                                                    f"{log_prefix} [Resend {resend_idx}/{resend_count}] 'receive' button not found within timeout."
                                                                                                                                                )
                                                                                                                                                break

                                                                                                                                            if not wait_action_time(
                                                                                                                                                min_ms,
                                                                                                                                                max_ms,
                                                                                                                                                stop_event,
                                                                                                                                                f"clicking 'receive' ({resend_idx}/{resend_count})",
                                                                                                                                                log_prefix,
                                                                                                                                            ):
                                                                                                                                                break
                                                                                                                                            profile_client.click('[data-nexa-target="receive-btn"]')
                                                                                                                                            log_terminal(
                                                                                                                                                f"{log_prefix} [Resend {resend_idx}/{resend_count}] Clicked 'receive'."
                                                                                                                                            )

                                                                                                                                            log_terminal(
                                                                                                                                                f"{log_prefix} [Resend {resend_idx}/{resend_count}] Waiting for 'Resend' button..."
                                                                                                                                            )
                                                                                                                                            resend_found = wait_until(
                                                                                                                                                lambda: bool(
                                                                                                                                                    profile_client.evaluate(
                                                                                                                                                        FIND_RESEND_BUTTON_JS
                                                                                                                                                    )
                                                                                                                                                ),
                                                                                                                                                stop_event=stop_event,
                                                                                                                                                timeout=30.0,
                                                                                                                                            )
                                                                                                                                            if stop_event.is_set():
                                                                                                                                                break
                                                                                                                                            if not resend_found:
                                                                                                                                                log_terminal(
                                                                                                                                                    f"{log_prefix} [Resend {resend_idx}/{resend_count}] 'Resend' button not found within timeout."
                                                                                                                                                )
                                                                                                                                                break

                                                                                                                                            if not wait_action_time(
                                                                                                                                                min_ms,
                                                                                                                                                max_ms,
                                                                                                                                                stop_event,
                                                                                                                                                f"clicking 'Resend' ({resend_idx}/{resend_count})",
                                                                                                                                                log_prefix,
                                                                                                                                            ):
                                                                                                                                                break
                                                                                                                                            try:
                                                                                                                                                profile_client.click('[data-nexa-target="resend-btn"]')
                                                                                                                                            except NexaAutomationError:
                                                                                                                                                profile_client.click_text("Resend")
                                                                                                                                            log_terminal(
                                                                                                                                                f"{log_prefix} [Resend {resend_idx}/{resend_count}] Clicked 'Resend'."
                                                                                                                                            )
                                                                                                                                    else:
                                                                                                                                        log_terminal(
                                                                                                                                            f"{log_prefix} 'Continue' button not found within timeout."
                                                                                                                                        )
                                                                                                                            else:
                                                                                                                                log_terminal(
                                                                                                                                    f"{log_prefix} 'Send code via SMS' option not found within timeout."
                                                                                                                                )
                                                                                                                    else:
                                                                                                                        log_terminal(
                                                                                                                            f"{log_prefix} 'I agree' button not found within timeout."
                                                                                                                        )
                                                                                                            else:
                                                                                                                log_terminal(
                                                                                                                    f"{log_prefix} 'Save' button not found within timeout."
                                                                                                                )
                                                                                                    else:
                                                                                                        log_terminal(
                                                                                                            f"{log_prefix} 'Next' button not found on Password page."
                                                                                                        )
                                                                                            else:
                                                                                                log_terminal(
                                                                                                    f"{log_prefix} Password field not found within timeout."
                                                                                                )
                                                                                    else:
                                                                                        log_terminal(
                                                                                            f"{log_prefix} 'Next' button not found on Lucky Number page."
                                                                                        )
                                                                        else:
                                                                            log_terminal(
                                                                                f"{log_prefix} Number input field not found within timeout."
                                                                            )
                                                                else:
                                                                    log_terminal(
                                                                        f"{log_prefix} 'Next' button not found on Gender page."
                                                                    )
                                                        else:
                                                            log_terminal(
                                                                f"{log_prefix} Gender option '{chosen_gender}' not found within timeout."
                                                            )
                                                else:
                                                    log_terminal(
                                                        f"{log_prefix} 'Next' button not found on DOB page."
                                                    )
                                        else:
                                            log_terminal(
                                                f"{log_prefix} Date of Birth field not found within timeout."
                                            )
                                else:
                                    log_terminal(f"{log_prefix} 'Next' button not found within timeout.")
                        else:
                            log_terminal(f"{log_prefix} Name fields not found within timeout.")
                else:
                    log_terminal(f"{log_prefix} 'Get Started' button not found within timeout.")
        except Exception as exc:
            log_terminal(f"{log_prefix} 2nd Link error: {exc}")

    if sub_profile_enabled and profile_id and not stop_event.is_set():
        run_sub_profile_step(
            browser=browser,
            parent_profile_id=profile_id,
            parent_name=name,
            task_index=task_index,
            first_url=first_url,
            ua1=ua1,
            claimed_number=claimed_number,
            min_ms=min_ms,
            max_ms=max_ms,
            resend_sub_count=resend_sub_count,
            stop_event=stop_event,
            profile_create_lock=profile_create_lock,
            log_prefix=log_prefix,
        )

    log_terminal(f"{log_prefix} Completed.")
    return {"profile_id": profile_id, "window_id": window_id, "name": name}


def run_lucky_profile_scheduler(
    first_url: str,
    second_url: str,
    total_profiles: int,
    max_workers: int,
    min_ms: int,
    max_ms: int,
    resend_count: int,
    resend_sub_count: int,
    ua1: str,
    ua2: str,
    sub_profile_enabled: bool,
    stop_event: threading.Event,
    p1_done_event: threading.Event,
    on_profile_done: Callable[[int, int], None],
) -> None:
    """Wait until Lucky Numbers is non-empty, then run `total_profiles` in Single/Parallel mode."""
    browser = NexaBrowser()
    mode_label = "Single" if max_workers == 1 else f"Parallel ({max_workers})"
    sub_label = "ON" if sub_profile_enabled else "OFF"
    log_terminal(
        f"[Scheduler] Watching Lucky Numbers... Target: {total_profiles} profile(s) | "
        f"Mode: {mode_label} | Sub Profile: {sub_label}"
    )

    while not stop_event.is_set():
        try:
            lucky_entries = browser.lucky_numbers.list()
        except Exception as exc:
            log_terminal(f"[Scheduler] Error reading Lucky Numbers: {exc}")
            if sleep_interruptible(1.5, stop_event):
                return
            continue

        if lucky_entries:
            log_terminal(
                f"[Scheduler] Lucky Numbers detected ({len(lucky_entries)} saved). "
                f"Starting {total_profiles} profile(s) in {mode_label} mode..."
            )
            break

        if p1_done_event.is_set():
            log_terminal("[Scheduler] Profile 1 finished and Lucky Numbers is empty. Stopping scheduler.")
            return

        if sleep_interruptible(1.0, stop_event):
            return

    if stop_event.is_set():
        return

    try:
        proxy_pref = browser.profiles.new_proxy_status()
        if isinstance(proxy_pref, dict):
            enabled = proxy_pref.get("enabled")
            log_terminal(f"[Scheduler] Browser New Profile Proxy toggle: {'ON' if enabled else 'OFF'}")
    except Exception:
        pass

    profile_create_lock = threading.Lock()
    lucky_claim_lock = threading.Lock()
    completed = 0
    on_profile_done(completed, total_profiles)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = [
            executor.submit(
                run_single_profile_task,
                idx,
                total_profiles,
                first_url,
                second_url,
                min_ms,
                max_ms,
                resend_count,
                resend_sub_count,
                ua1,
                ua2,
                sub_profile_enabled,
                stop_event,
                profile_create_lock,
                lucky_claim_lock,
            )
            for idx in range(1, total_profiles + 1)
        ]

        for future in as_completed(futures):
            try:
                result = future.result()
                if not result.get("skipped"):
                    completed += 1
                    on_profile_done(completed, total_profiles)
            except Exception as exc:
                log_terminal(f"[Scheduler] Profile task failed: {exc}")

    if not stop_event.is_set():
        log_terminal(f"[Scheduler] All {completed}/{total_profiles} profile task(s) finished.")


def run_profile1_loop(
    first_url: str,
    min_ms: int,
    max_ms: int,
    ua1: str,
    stop_event: threading.Event,
    p1_done_event: threading.Event,
    on_stats: Callable[[int, int, int], None],
) -> None:
    """Independent auto-loop running on Fixed Profile 1."""
    browser = NexaBrowser()
    checked_count = 0
    lucky_count = 0
    removed_count = 0
    on_stats(checked_count, lucky_count, removed_count)

    try:
        if ua1.strip():
            apply_user_agent(browser, ua1, "UA-1", "[Profile 1]")

        while not stop_event.is_set():
            entries = browser.numbers.list()
            if not entries:
                log_terminal("[Profile 1] Save pasted numbers list is empty. Stopping Profile 1 loop.")
                break

            top_number = extract_top_number(entries)
            log_terminal(
                f"\n[Profile 1] [#{checked_count + 1}] Top number: {top_number} (Remaining: {len(entries)})"
            )

            try:
                log_terminal(f"[Profile 1] Loading 1st Link: {first_url}")
                loaded_url = navigate_with_retry(
                    browser,
                    first_url,
                    stop_event,
                    check_input_ready=True,
                    log_prefix="[Profile 1]",
                )
                if stop_event.is_set():
                    break
                log_terminal(f"[Profile 1] Page loaded: {loaded_url}")

                log_terminal("[Profile 1] Waiting for the input box below 'Enter your' (or 'Allow all')...")
                input_found = wait_for_target_handling_allow_all(
                    client=browser,
                    target_js=FIND_INPUT_JS,
                    min_ms=min_ms,
                    max_ms=max_ms,
                    stop_event=stop_event,
                    log_prefix="[Profile 1]",
                    timeout=30.0,
                )
                if stop_event.is_set():
                    break
                if not input_found:
                    raise TimeoutError("Could not find the input box on the page.")

                if not wait_action_time(min_ms, max_ms, stop_event, "filling number", log_prefix="[Profile 1]"):
                    break
                if dismiss_allow_all_if_present(browser, min_ms, max_ms, stop_event, "[Profile 1]"):
                    if not wait_for_target_handling_allow_all(
                        client=browser,
                        target_js=FIND_INPUT_JS,
                        min_ms=min_ms,
                        max_ms=max_ms,
                        stop_event=stop_event,
                        log_prefix="[Profile 1]",
                        timeout=30.0,
                    ):
                        raise TimeoutError("Could not find the input box after 'Allow all'.")
                browser.fill('[data-nexa-target="number-input"]', top_number)
                log_terminal("[Profile 1] Number entered into the input box.")

                log_terminal("[Profile 1] Looking for the 'Search' button...")
                search_found = wait_until(
                    lambda: bool(browser.evaluate(FIND_SEARCH_BUTTON_JS)),
                    stop_event=stop_event,
                    timeout=30.0,
                )
                if stop_event.is_set():
                    break
                if not search_found:
                    raise TimeoutError("Could not find the 'Search' button on the page.")

                log_terminal("[Profile 1] 'Search' button found.")
                if not wait_action_time(min_ms, max_ms, stop_event, "clicking 'Search'", log_prefix="[Profile 1]"):
                    break

                url_before_click = browser.url()
                try:
                    browser.click_text("Search")
                except NexaAutomationError:
                    browser.click('[data-nexa-target="search-btn"]')
                log_terminal("[Profile 1] Clicked 'Search'. Checking result page...")

                found_create_btn = detect_create_new_account(
                    browser=browser,
                    previous_url=url_before_click,
                    stop_event=stop_event,
                )
                if stop_event.is_set():
                    break

                checked_count += 1
                if found_create_btn:
                    browser.lucky_numbers.add(top_number)
                    browser.numbers.remove(0)
                    lucky_count += 1
                    log_terminal(
                        f"[Profile 1] 'Create new account' found -> Saved {top_number} to Lucky Numbers and removed from list."
                    )
                else:
                    browser.numbers.remove(0)
                    removed_count += 1
                    log_terminal(
                        f"[Profile 1] 'Create new account' not found -> Removed {top_number} from Save pasted numbers."
                    )

                on_stats(checked_count, lucky_count, removed_count)

                if sleep_interruptible(0.6, stop_event):
                    break

            except Exception as exc:
                log_terminal(f"[Profile 1] Cycle error (will retry in 2s): {exc}")
                if sleep_interruptible(2.0, stop_event):
                    break
    finally:
        p1_done_event.set()


class AutomationApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("NexaBrowser Automation")
        self.root.geometry("440x570")
        self.root.resizable(False, False)

        self.stop_event = threading.Event()
        self.running = False
        self.is_parallel = False
        self.sub_profile_on = False

        # UA-1 (3 slots) & UA-2 (2 slots) state
        self.ua1_slots = [DEFAULT_UA1_1, DEFAULT_UA1_2, DEFAULT_UA1_3]
        self.ua1_active_idx = 0
        self.ua2_slots = [DEFAULT_UA2_1, DEFAULT_UA2_2]
        self.ua2_active_idx = 0

        container = tk.Frame(root, padx=16, pady=12)
        container.pack(fill="both", expand=True)

        tk.Label(container, text="1st Link (Fixed Profile 1):", anchor="w").pack(fill="x")
        self.first_url_var = tk.StringVar(value=DEFAULT_FIRST_URL)
        self.first_url_entry = tk.Entry(container, textvariable=self.first_url_var)
        self.first_url_entry.pack(fill="x", pady=(3, 7))
        self.first_url_entry.focus_set()

        tk.Label(container, text="2nd Link (New Profile):", anchor="w").pack(fill="x")
        self.second_url_var = tk.StringVar(value=DEFAULT_SECOND_URL)
        self.second_url_entry = tk.Entry(container, textvariable=self.second_url_var)
        self.second_url_entry.pack(fill="x", pady=(3, 7))

        # UA-1 header + 3 compact selector buttons
        ua1_hdr = tk.Frame(container)
        ua1_hdr.pack(fill="x")
        tk.Label(ua1_hdr, text="UA-1 (Fixed Profile 1 & Sub Profile):", anchor="w").pack(side="left")
        self.ua1_btns: list[tk.Button] = []
        for idx in (2, 1, 0):
            btn = tk.Button(
                ua1_hdr,
                text=str(idx + 1),
                width=3,
                command=lambda i=idx: self.select_ua1(i),
                pady=0,
            )
            btn.pack(side="right", padx=(3, 0))
            self.ua1_btns.append(btn)
        self.ua1_btns.reverse()

        self.ua1_var = tk.StringVar(value=self.ua1_slots[0])
        self.ua1_entry = tk.Entry(container, textvariable=self.ua1_var)
        self.ua1_entry.pack(fill="x", pady=(3, 7))
        self._refresh_ua1_buttons()

        # UA-2 header + 2 compact selector buttons
        ua2_hdr = tk.Frame(container)
        ua2_hdr.pack(fill="x")
        tk.Label(ua2_hdr, text="UA-2 (New Profiles):", anchor="w").pack(side="left")
        self.ua2_btns: list[tk.Button] = []
        for idx in (1, 0):
            btn = tk.Button(
                ua2_hdr,
                text=str(idx + 1),
                width=3,
                command=lambda i=idx: self.select_ua2(i),
                pady=0,
            )
            btn.pack(side="right", padx=(3, 0))
            self.ua2_btns.append(btn)
        self.ua2_btns.reverse()

        self.ua2_var = tk.StringVar(value=self.ua2_slots[0])
        self.ua2_entry = tk.Entry(container, textvariable=self.ua2_var)
        self.ua2_entry.pack(fill="x", pady=(3, 7))
        self._refresh_ua2_buttons()

        tk.Label(container, text="Action Time Range (ms):", anchor="w").pack(fill="x")
        self.action_time_var = tk.StringVar(value="400-1500")
        self.action_time_entry = tk.Entry(container, textvariable=self.action_time_var)
        self.action_time_entry.pack(fill="x", pady=(3, 7))

        profile_row = tk.Frame(container)
        profile_row.pack(fill="x", pady=(0, 7))
        tk.Label(profile_row, text="Profile Number (Total):", anchor="w").pack(side="left")
        self.profile_count_var = tk.StringVar(value="10")
        self.profile_count_entry = tk.Entry(profile_row, textvariable=self.profile_count_var, width=10)
        self.profile_count_entry.pack(side="right")

        resend_row = tk.Frame(container)
        resend_row.pack(fill="x", pady=(0, 7))
        tk.Label(resend_row, text="resend-1P:", anchor="w").pack(side="left")
        self.resend_count_var = tk.StringVar(value="3")
        self.resend_count_entry = tk.Entry(resend_row, textvariable=self.resend_count_var, width=10)
        self.resend_count_entry.pack(side="right")

        sub_row = tk.Frame(container)
        sub_row.pack(fill="x", pady=(0, 7))
        tk.Label(sub_row, text="Sub Profile:", anchor="w").pack(side="left")
        self.sub_profile_toggle_btn = tk.Button(
            sub_row,
            text="OFF",
            width=12,
            command=self.toggle_sub_profile,
            bg="#5f6368",
            fg="white",
            activebackground="#494c50",
            activeforeground="white",
            pady=2,
        )
        self.sub_profile_toggle_btn.pack(side="right")

        resend_sub_row = tk.Frame(container)
        resend_sub_row.pack(fill="x", pady=(0, 7))
        tk.Label(resend_sub_row, text="resend sub:", anchor="w").pack(side="left")
        self.resend_sub_var = tk.StringVar(value="3")
        self.resend_sub_entry = tk.Entry(resend_sub_row, textvariable=self.resend_sub_var, width=10)
        self.resend_sub_entry.pack(side="right")

        seq_row = tk.Frame(container)
        seq_row.pack(fill="x", pady=(0, 7))
        tk.Label(seq_row, text="Sequence Mode:", anchor="w").pack(side="left")
        self.sequence_toggle_btn = tk.Button(
            seq_row,
            text="Single",
            width=12,
            command=self.toggle_sequence_mode,
            bg="#5f6368",
            fg="white",
            activebackground="#494c50",
            activeforeground="white",
            pady=2,
        )
        self.sequence_toggle_btn.pack(side="right")

        parallel_row = tk.Frame(container)
        parallel_row.pack(fill="x", pady=(0, 10))
        self.parallel_label = tk.Label(parallel_row, text="Parallel Count:", anchor="w", fg="#888888")
        self.parallel_label.pack(side="left")
        self.parallel_count_var = tk.StringVar(value="3")
        self.parallel_count_entry = tk.Entry(
            parallel_row,
            textvariable=self.parallel_count_var,
            width=10,
            state="disabled",
        )
        self.parallel_count_entry.pack(side="right")

        btn_row = tk.Frame(container)
        btn_row.pack(fill="x", pady=(0, 8))

        self.start_button = tk.Button(
            btn_row,
            text="Start Loop",
            command=self.on_start,
            bg="#1a73e8",
            fg="white",
            activebackground="#1558b0",
            activeforeground="white",
            pady=6,
        )
        self.start_button.pack(side="left", fill="x", expand=True, padx=(0, 6))

        self.stop_button = tk.Button(
            btn_row,
            text="Stop",
            command=self.on_stop,
            bg="#d93025",
            fg="white",
            activebackground="#a50e0e",
            activeforeground="white",
            pady=6,
            state="disabled",
        )
        self.stop_button.pack(side="left", fill="x", expand=True, padx=(6, 0))

        self.stats_var = tk.StringVar(value="Checked: 0  |  Lucky: 0  |  Removed: 0  |  Profiles: 0/0")
        tk.Label(
            container,
            textvariable=self.stats_var,
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(fill="x")

        self._checked = 0
        self._lucky = 0
        self._removed = 0
        self._profiles_done = 0
        self._profiles_total = 0

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _refresh_ua1_buttons(self) -> None:
        for i, btn in enumerate(self.ua1_btns):
            if i == self.ua1_active_idx:
                btn.configure(bg="#1a73e8", fg="white", activebackground="#1558b0", activeforeground="white")
            else:
                btn.configure(bg="#e0e0e0", fg="#222222", activebackground="#cccccc", activeforeground="#000000")

    def select_ua1(self, idx: int) -> None:
        self.ua1_slots[self.ua1_active_idx] = self.ua1_var.get()
        self.ua1_active_idx = idx
        self.ua1_var.set(self.ua1_slots[idx])
        self._refresh_ua1_buttons()

    def _refresh_ua2_buttons(self) -> None:
        for i, btn in enumerate(self.ua2_btns):
            if i == self.ua2_active_idx:
                btn.configure(bg="#1a73e8", fg="white", activebackground="#1558b0", activeforeground="white")
            else:
                btn.configure(bg="#e0e0e0", fg="#222222", activebackground="#cccccc", activeforeground="#000000")

    def select_ua2(self, idx: int) -> None:
        self.ua2_slots[self.ua2_active_idx] = self.ua2_var.get()
        self.ua2_active_idx = idx
        self.ua2_var.set(self.ua2_slots[idx])
        self._refresh_ua2_buttons()

    def _refresh_stats_label(self) -> None:
        self.stats_var.set(
            f"Checked: {self._checked}  |  Lucky: {self._lucky}  |  "
            f"Removed: {self._removed}  |  Profiles: {self._profiles_done}/{self._profiles_total}"
        )

    def update_stats(self, checked: int, lucky: int, removed: int) -> None:
        def _apply() -> None:
            self._checked = checked
            self._lucky = lucky
            self._removed = removed
            self._refresh_stats_label()

        self.root.after(0, _apply)

    def update_profile_progress(self, done: int, total: int) -> None:
        def _apply() -> None:
            self._profiles_done = done
            self._profiles_total = total
            self._refresh_stats_label()

        self.root.after(0, _apply)

    def toggle_sub_profile(self) -> None:
        self.sub_profile_on = not self.sub_profile_on
        if self.sub_profile_on:
            self.sub_profile_toggle_btn.configure(
                text="ON",
                bg="#188038",
                activebackground="#137333",
            )
        else:
            self.sub_profile_toggle_btn.configure(
                text="OFF",
                bg="#5f6368",
                activebackground="#494c50",
            )

    def toggle_sequence_mode(self) -> None:
        self.is_parallel = not self.is_parallel
        if self.is_parallel:
            self.sequence_toggle_btn.configure(
                text="Parallel",
                bg="#188038",
                activebackground="#137333",
            )
            self.parallel_label.configure(fg="#000000")
            self.parallel_count_entry.configure(state="normal")
        else:
            self.sequence_toggle_btn.configure(
                text="Single",
                bg="#5f6368",
                activebackground="#494c50",
            )
            self.parallel_label.configure(fg="#888888")
            self.parallel_count_entry.configure(state="disabled")

    def set_running(self, running: bool) -> None:
        self.running = running

        def _update() -> None:
            input_state = "disabled" if running else "normal"
            self.start_button.configure(state=input_state, text="Running..." if running else "Start Loop")
            self.stop_button.configure(state="normal" if running else "disabled")
            self.first_url_entry.configure(state=input_state)
            self.second_url_entry.configure(state=input_state)
            self.ua1_entry.configure(state=input_state)
            for btn in self.ua1_btns:
                btn.configure(state=input_state)
            self.ua2_entry.configure(state=input_state)
            for btn in self.ua2_btns:
                btn.configure(state=input_state)
            self.action_time_entry.configure(state=input_state)
            self.profile_count_entry.configure(state=input_state)
            self.resend_count_entry.configure(state=input_state)
            self.sub_profile_toggle_btn.configure(state=input_state)
            self.resend_sub_entry.configure(state=input_state)
            self.sequence_toggle_btn.configure(state=input_state)
            if running:
                self.parallel_count_entry.configure(state="disabled")
            else:
                self.parallel_count_entry.configure(state="normal" if self.is_parallel else "disabled")

        self.root.after(0, _update)

    def on_start(self) -> None:
        try:
            self.ua1_slots[self.ua1_active_idx] = self.ua1_var.get()
            self.ua2_slots[self.ua2_active_idx] = self.ua2_var.get()

            first_url = normalize_url(self.first_url_var.get(), "1st Link")
            second_url = normalize_url(self.second_url_var.get(), "2nd Link")
            ua1 = self.ua1_var.get().strip()
            ua2 = self.ua2_var.get().strip()
            min_ms, max_ms = parse_action_time_range(self.action_time_var.get())
            total_profiles = parse_positive_int(self.profile_count_var.get(), "Profile Number")
            resend_count = parse_positive_int(self.resend_count_var.get(), "resend-1P")
            resend_sub_count = parse_positive_int(self.resend_sub_var.get(), "resend sub")
            max_workers = (
                parse_positive_int(self.parallel_count_var.get(), "Parallel Count")
                if self.is_parallel
                else 1
            )
            sub_enabled = self.sub_profile_on
        except ValueError as exc:
            messagebox.showerror("Invalid Input", str(exc))
            return

        self.stop_event.clear()
        p1_done_event = threading.Event()
        self.update_profile_progress(0, total_profiles)
        self.set_running(True)

        mode_text = "Single" if max_workers == 1 else f"Parallel ({max_workers})"
        sub_text = "ON" if sub_enabled else "OFF"
        log_terminal(
            f"--- Starting Automation (UA-1 #{self.ua1_active_idx + 1} | UA-2 #{self.ua2_active_idx + 1} | "
            f"Action Time: {min_ms}-{max_ms} ms | Profiles: {total_profiles} | "
            f"resend-1P: {resend_count} | Sub Profile: {sub_text} | resend sub: {resend_sub_count} | "
            f"Mode: {mode_text}) ---"
        )

        def _coordinator() -> None:
            p1_thread = threading.Thread(
                target=run_profile1_loop,
                args=(first_url, min_ms, max_ms, ua1, self.stop_event, p1_done_event, self.update_stats),
                daemon=True,
            )
            scheduler_thread = threading.Thread(
                target=run_lucky_profile_scheduler,
                args=(
                    first_url,
                    second_url,
                    total_profiles,
                    max_workers,
                    min_ms,
                    max_ms,
                    resend_count,
                    resend_sub_count,
                    ua1,
                    ua2,
                    sub_enabled,
                    self.stop_event,
                    p1_done_event,
                    self.update_profile_progress,
                ),
                daemon=True,
            )
            p1_thread.start()
            scheduler_thread.start()

            p1_thread.join()
            scheduler_thread.join()

            log_terminal("--- Automation Stopped ---")
            self.set_running(False)

        threading.Thread(target=_coordinator, daemon=True).start()

    def on_stop(self) -> None:
        if self.running and not self.stop_event.is_set():
            self.stop_event.set()
            log_terminal("Stop requested. Finishing active steps...")

    def on_close(self) -> None:
        self.stop_event.set()
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    AutomationApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
