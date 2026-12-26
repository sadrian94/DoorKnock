"""Conservative support for labelled native radio groups and ARIA listboxes.

Reading a page never opens a menu. Keep element handles so that a rerender
cannot silently retarget a reviewed action to another question.
"""

TRIGGERS = 'button[aria-haspopup="listbox"], button[role="combobox"], input[role="combobox"]'

_INSPECT = r"""(e, index) => {
 const clean = text => (text || '').trim().replace(/\s+/g, ' ');
 const label = node => {
   const ids = node.getAttribute('aria-labelledby');
   if (ids) {
     const refs = ids.trim().split(/\s+/).map(id => document.getElementById(id));
     return refs.every(r => r && r !== node) ? clean(refs.map(r => r.innerText).join(' ')) : '';
   }
   return clean(node.getAttribute('aria-label') || node.labels?.[0]?.innerText);
 };
 const required = node => node.required || node.getAttribute('aria-required') === 'true';
 const disabled = node => node.matches(':disabled') || !!node.closest('[aria-disabled="true"],[inert]');
 if (!e.isConnected || disabled(e)) return null;
 let members, labels, question, selected, needed, id;
 const radio = e.type === 'radio';
 if (radio) {
   const group = e.closest('fieldset,[role="radiogroup"]');
   if (!group || !e.name) return null;
   members = Array.from(document.querySelectorAll('input[type="radio"]'))
     .filter(r => r.form === e.form && r.name === e.name);
   if (members[0] !== e || members.length < 2 ||
       members.some(r => r.closest('fieldset,[role="radiogroup"]') !== group ||
         !r.getClientRects().length || getComputedStyle(r).visibility !== 'visible') ||
       group.querySelectorAll('input[type="radio"]').length !== members.length) return null;
   question = label(group) || clean(group.querySelector(':scope > legend')?.innerText);
   labels = members.map(label);
   selected = labels[members.findIndex(r => r.checked)] || '';
   needed = required(group) || members.some(required);
   id = e.name;
 } else {
   const safeButton = e.tagName === 'BUTTON' && e.type === 'button' &&
     e.matches('[aria-haspopup="listbox"],[role="combobox"]');
   const safeInput = e.matches('input[role="combobox"][readonly]') && ['text','search'].includes(e.type);
   if (!(safeButton || safeInput) || e.closest('a[href]')) return null;
   id = e.getAttribute('aria-controls') || e.getAttribute('aria-owns');
   if (!id || /\s/.test(id) || document.querySelectorAll('#' + CSS.escape(id)).length > 1) return null;
   question = label(e);
   const shown = clean(e.tagName === 'INPUT' ? e.value : e.innerText);
   selected = /^(?:select(?: one| an option)?|choose(?: one| an option)?)?(\.\.\.|…)?$/i.test(shown) ? '' : shown;
   needed = required(e);
   const list = document.getElementById(id);
   // Some widgets unmount the options immediately after a successful click.
   if (!list) {
     if (index === null && selected && question && e.getAttribute('aria-expanded') === 'false')
       return {label: question, kind: 'listbox', name: id, required: !!needed, filled: true, selected};
     return null;
   }
   if (list.getAttribute('role') !== 'listbox' || list.getAttribute('aria-multiselectable') === 'true'
       || disabled(list) || list.getAttribute('aria-busy') === 'true') return null;
   members = Array.from(list.querySelectorAll('[role="option"]'));
   if (!members.length || members.some(o => o.closest('[role="listbox"]') !== list ||
       o.closest('a,input,button:not([type="button"]),label,select,textarea') ||
       o.querySelector('a,button,input,label,select,textarea') ||
       o.getAttribute('aria-hidden') === 'true' || o.hidden)) return null;
   labels = members.map(o => clean(o.textContent));
   const marked = members.filter(o => o.getAttribute('aria-selected') === 'true');
   if (marked.length > 1 || (marked.length && clean(marked[0].textContent) !== selected)) return null;
 }
 if (!question || labels.some(s => !s) || new Set(labels.map(s => s.toLowerCase())).size !== labels.length ||
     members.some(disabled)) return null;
 if (index !== null) return members[index];
 return {label: question, kind: radio ? 'radio' : 'listbox', name: id, required: !!needed,
         options: labels, codes: members.map(o => o.getAttribute('value') ?? o.dataset.value ?? null),
         filled: !!selected, selected};
}"""


def inspect(control):
    return control.evaluate(_INSPECT, None)


def verify(control, row, before):
    details = inspect(control)
    if (not details or not control.is_visible()
            or any(row[k] != v for k, v in details.items() if k not in ("filled", "selected"))
            or details["selected"] != ("" if before else row["value"])):
        raise ValueError("Choice changed or could not be verified. Check the form and rescan.")


def choose(page, url, control, row):
    index = row["options"].index(row["value"])
    if row["kind"] == "listbox":
        if control.get_attribute("aria-expanded") == "false":
            control.click()
        verify(control, row, True)
    if page.url != url:
        raise ValueError("Page changed, rescan")
    option = control.evaluate_handle(_INSPECT, index).as_element()
    if not option or not option.is_visible() or not option.is_enabled():
        raise ValueError("Option unavailable, rescan")
    verify(control, row, True)
    if row["kind"] == "radio":
        option.check()
    else:
        option.click()
