/* Picker and chip controller adapted from S1 signup.js (b0c2996ea2bb7b46aaadffdba7ebcdbf2f83af8a). */
(() => {
    // The native select remains the submitted value and the no-JavaScript control.
    function signupFlag({ flag, country }) {
        const marker = document.createElement('span');
        marker.className = 'tit-signup-flag';
        marker.setAttribute('aria-hidden', 'true');
        marker.hidden = !/^[A-Z]{2}$/.test(country || '');
        if (!marker.hidden) {
            marker.classList.add('tit-signup-flag-atlas');
            const [column, row] = [...country].map(letter => (letter.charCodeAt(0) - 65) * 4);
            marker.style.backgroundPosition = `${column}% ${row}%`;
        }
        if (!flag) return marker;
        const image = document.createElement('img');
        image.className = 'tit-signup-flag';
        image.alt = '';
        image.width = 20;
        image.height = 15;
        image.addEventListener('error', () => image.replaceWith(marker), { once: true });
        image.src = flag;
        return image;
    }

    function readPicker(picker) {
        const option = picker.querySelector('select').selectedOptions[0];
        const suggestion = option.value === 'other' ? picker.querySelector('.tit-signup-tell input').value.trim() : '';
        return { value: option.value, suggestion, label: suggestion || option.textContent.trim(),
            flag: option.dataset.flag, country: option.dataset.country };
    }

    function enhancePicker(picker, optionalDraft = false) {
        const select = picker.querySelector('select');
        const label = picker.querySelector('label');
        const tellLabel = picker.querySelector('.tit-signup-tell');
        const tell = tellLabel?.querySelector('input');
        const tellButton = document.createElement('button');
        const required = select.required;
        const choices = [...select.options];
        const search = document.createElement('input');
        const list = document.createElement('ul');
        const status = document.createElement('span');
        search.type = 'text';
        search.id = `${select.id}-search`;
        search.placeholder = 'Type to search';
        search.autocomplete = 'off';
        search.required = required;
        search.setAttribute('role', 'combobox');
        search.setAttribute('aria-autocomplete', 'list');
        search.setAttribute('aria-expanded', 'false');
        list.id = `${select.id}-results`;
        list.className = 'tit-signup-results';
        list.setAttribute('role', 'listbox');
        list.setAttribute('aria-label', label.textContent);
        list.hidden = true;
        search.setAttribute('aria-controls', list.id);
        status.className = 'tit-signup-search-status';
        status.setAttribute('role', 'status');
        select.after(search);
        select.parentElement.after(list, status);
        select.hidden = true;
        select.required = false;
        label.htmlFor = search.id;
        if (tellLabel) {
            tellLabel.id = `${select.id}-tell`;
            tellButton.type = 'button';
            tellButton.className = 'tit-signup-link';
            tellButton.textContent = 'Not listed? Tell us';
            tellButton.setAttribute('aria-label', tell.getAttribute('aria-label'));
            tellButton.setAttribute('aria-controls', tellLabel.id);
            tellButton.addEventListener('click', () => {
                selectOption(choices.find(option => option.value === 'other'));
                tell.focus();
            });
            tellLabel.before(tellButton);
        }

        let active = -1;
        let editing = false;
        const matchKey = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

        function sync() {
            const option = select.selectedOptions[0];
            search.value = option.value ? option.textContent.trim() : '';
            search.setCustomValidity('');
            if (tellLabel) {
                const custom = option.value === 'other';
                tellLabel.hidden = !custom;
                tell.disabled = !custom;
                tellButton.hidden = custom;
                tell.required = custom && !optionalDraft;
                if (!custom) tell.value = '';
            }
            const flag = picker.querySelector('.tit-signup-select img, .tit-signup-select .tit-signup-flag');
            if (flag) flag.replaceWith(signupFlag(option.dataset));
        }

        function close() {
            list.hidden = true;
            search.setAttribute('aria-expanded', 'false');
            search.removeAttribute('aria-activedescendant');
            status.textContent = '';
            active = -1;
            editing = false;
        }

        function selectOption(option) {
            select.value = option.value;
            select.dispatchEvent(new Event('change', { bubbles: true }));
            search.focus();
        }

        function open(query = '') {
            const key = matchKey(query.trim());
            const prefix = option => matchKey(option.textContent.trim()).startsWith(key)
                || matchKey(option.value) === key;
            const matched = choices.filter(option => option.value && option.value !== 'other'
                && (prefix(option) || matchKey(option.textContent).includes(key)))
                .sort((a, b) => Number(prefix(b)) - Number(prefix(a)));
            const shown = [...matched, ...choices.filter(option => option.value === 'other')];
            if (!required && !key && select.value) shown.unshift(choices[0]);
            list.replaceChildren(...shown.map(option => {
                const item = document.createElement('li');
                item.id = `${list.id}-${option.index}`;
                item.setAttribute('role', 'option');
                item.setAttribute('aria-selected', String(option.value === select.value));
                if (option.dataset.country) item.append(signupFlag(option.dataset));
                const text = document.createElement('span');
                text.textContent = option.value ? option.textContent.trim() : 'Clear selection';
                item.append(text);
                item.addEventListener('mousedown', event => event.preventDefault());
                item.addEventListener('click', () => selectOption(option));
                return item;
            }));
            active = -1;
            search.removeAttribute('aria-activedescendant');
            search.setAttribute('aria-expanded', 'true');
            status.textContent = matched.length
                ? `${matched.length} ${matched.length === 1 ? 'result' : 'results'}`
                : (tellLabel ? 'No matches. Tell us below.' : 'No matches.');
            list.hidden = false;
            list.scrollTop = 0;
        }

        select.addEventListener('change', () => { close(); sync(); });
        search.addEventListener('focus', () => search.select());
        search.addEventListener('click', () => {
            if (list.hidden) {
                search.select();
                open();
            }
        });
        search.addEventListener('input', () => {
            editing = true;
            search.setCustomValidity('Choose a result, or tell us below.');
            open(search.value);
        });
        search.addEventListener('keydown', event => {
            if (event.isComposing) return;
            if (event.key === 'Escape' && !list.hidden) {
                event.preventDefault();
                event.stopPropagation();
                close();
                sync();
            } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
                event.preventDefault();
                if (list.hidden) open();
                const items = [...list.children];
                if (!items.length) return;
                const change = event.key === 'ArrowDown' ? 1 : -1;
                active = (active === -1 && change === -1 ? items.length - 1
                    : (active + change + items.length) % items.length);
                items.forEach((item, index) => {
                    item.setAttribute('aria-selected', String(index === active));
                });
                const item = items[active];
                search.setAttribute('aria-activedescendant', item.id);
                item.scrollIntoView({ block: 'nearest' });
            } else if (event.key === 'Enter' && !list.hidden) {
                event.preventDefault();
                if (active >= 0) list.children[active].click();
            }
        });
        search.addEventListener('blur', () => {
            if (editing && !search.value && !required) select.value = '';
            close();
            sync();
        });
        sync();
    }

    function initPlaces(panel) {
        const pickers = [...panel.querySelectorAll('[data-picker]')];
        const otherPicker = pickers[pickers.length - 1];
        const other = panel.querySelector('[data-other]');
        const add = panel.querySelector('[data-add-place]');
        const chips = panel.querySelector('.tit-signup-chips');
        const result = panel.querySelector('.tit-signup-result');
        const hidden = panel.querySelector('[name=alt_other_places]');
        const selected = new Map();

        for (const picker of pickers) enhancePicker(picker, picker === otherPicker);
        const otherSelect = otherPicker.querySelector('select');
        const otherTell = otherPicker.querySelector('.tit-signup-tell input');
        const otherSearch = otherPicker.querySelector('[role=combobox]');
        // Once enhanced, the chip JSON is the only submitted additional-place field.
        otherSelect.removeAttribute('name');
        otherTell.removeAttribute('name');

        function showOther(show) {
            add.setAttribute('aria-expanded', String(show));
            other.hidden = !show;
            if (show) otherSearch.focus();
            else {
                otherSelect.value = '';
                otherSelect.dispatchEvent(new Event('change'));
            }
        }

        function serialize() {
            hidden.value = JSON.stringify([...selected.values()].map(({value, suggestion}) => ({value, suggestion})));
        }

        function addChip(choice) {
            const key = choice.suggestion ? `other:${choice.suggestion.toLowerCase()}` : choice.value;
            if (selected.has(key)) return true;
            if (selected.size >= 100) {
                result.textContent = 'Remove a place before adding another.';
                return false;
            }
            const item = document.createElement('li');
            if (choice.country) item.append(signupFlag(choice));
            const label = document.createElement('span');
            label.textContent = choice.label;
            const remove = document.createElement('button');
            remove.type = 'button';
            remove.textContent = '×';
            remove.setAttribute('aria-label', `Remove ${choice.label}`);
            remove.addEventListener('click', () => {
                selected.delete(key);
                serialize();
                item.remove();
                add.focus();
            });
            item.append(label, remove);
            chips.append(item);
            selected.set(key, choice);
            serialize();
            return true;
        }

        function savePlace() {
            const choice = readPicker(otherPicker);
            if (!choice.value || (choice.value === 'other' && !choice.suggestion)) {
                result.textContent = 'Choose a place or tell us which place to add.';
                (choice.value === 'other' ? otherTell : otherSearch).focus();
                return false;
            }
            if (!addChip(choice)) return false;
            result.textContent = '';
            showOther(false);
            add.focus();
            return true;
        }

        for (const choice of JSON.parse(hidden.value)) {
            otherSelect.value = choice.value;
            if (!otherSelect.value) continue;
            otherTell.value = choice.suggestion;
            addChip(readPicker(otherPicker));
        }
        showOther(false);
        add.hidden = false;
        panel.querySelector('[data-save-place]').hidden = false;
        add.addEventListener('click', () => showOther(other.hidden));
        panel.querySelector('[data-save-place]').addEventListener('click', savePlace);
        const form = panel.closest('form');
        panel.addEventListener('invalid', () => {
            const details = panel.closest('details');
            if (details) details.open = true;
        }, true);
        form.addEventListener('submit', event => {
            if (!other.hidden && readPicker(otherPicker).value && !savePlace()) event.preventDefault();
        });
        panel.dataset.ready = "";
    }

    document.querySelectorAll('[data-alt-places]:not([data-ready])').forEach(initPlaces);
    for (const picker of document.querySelectorAll('[data-open-roles-country]:not([data-ready])')) {
        enhancePicker(picker);
        picker.dataset.ready = '';
    }
    for (const form of document.querySelectorAll('form[data-alt-list-choices]:not([data-alt-list-ready])')) {
        form.dataset.altListReady = '';
        const boxes = [...form.querySelectorAll('input[type=checkbox][name^=alt_list_]')];
        const error = form.querySelector('[data-alt-list-error]');
        form.addEventListener('change', () => {
            if (boxes.some(box => box.checked)) error.hidden = true;
        });
        form.addEventListener('submit', event => {
            if (boxes.some(box => box.checked)) return;
            event.preventDefault();
            error.hidden = false;
            boxes[0].focus();
        });
    }
})();
