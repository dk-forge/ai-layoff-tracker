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

    // One shared place hierarchy (city, metro, state, country, world region): assets/locations.v1.json.
    const fold = text => text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
    const places = { promise: null, data: null, index: null };

    function loadPlaces(url) {
        if (!places.promise) {
            places.promise = fetch(url, { credentials: 'same-origin' })
                .then(response => {
                    if (!response.ok) throw new Error('Places unavailable');
                    return response.json();
                })
                .then(data => {
                    const cities = new Map(data.cities.map(row => [row[0], row]));
                    const name = id => (cities.get(id)?.[1] || data.metros[id]?.n || data.admin[id]?.n
                        || data.countries[id]?.n || data.regions[id]);
                    const index = [...Object.keys(data.metros), ...Object.keys(data.admin),
                        ...Object.keys(data.countries), ...cities.keys()].map(id => ({
                        id, key: fold(name(id)), pop: cities.has(id) ? cities.get(id)[4] : 5e6,
                    }));
                    Object.assign(places, { data, cities, name, index });
                    return data;
                })
                .catch(error => { places.promise = null; throw error; });
        }
        return places.promise;
    }

    function placeParts(id) {
        const { data, cities } = places;
        id = data.legacy[id] || id;
        const city = cities.get(id);
        if (city) return { city: id, metro: city[5], state: city[3], country: city[2] };
        if (data.metros[id]) return { city: '', metro: id, state: data.metros[id].a, country: data.metros[id].c };
        if (data.admin[id]) return { city: '', metro: '', state: id, country: data.admin[id].c };
        return { city: '', metro: '', state: '', country: id };
    }

    // "City, State, Country" in the US, Canada and the UK; "City, Country" elsewhere.
    function placeLabel(id) {
        const part = placeParts(id);
        const label = [];
        const first = part.city || part.metro;
        if (first) label.push(places.name(first));
        if (part.state && (['US', 'CA', 'GB'].includes(part.country) || !first)) label.push(places.name(part.state));
        label.push(places.name(part.country));
        return label.join(', ');
    }

    function placeMatches(query, limit = 5, broadOnly = false) {
        const key = fold(query);
        if (!key || !places.data) return [];
        const found = [];
        for (const entry of places.index) {
            if (broadOnly && (entry.id.startsWith('gn:') || entry.id.startsWith('metro:'))) continue;
            let rank;
            if (entry.key === key) rank = 0;
            else if (entry.key.startsWith(key)) rank = 1;
            else if (entry.key.split(' ').some(word => word.startsWith(key))) rank = 2;
            else continue;
            found.push([rank, -entry.pop, entry.id]);
        }
        found.sort((a, b) => a[0] - b[0] || a[1] - b[1] || (a[2] < b[2] ? -1 : 1));
        let ids = found.slice(0, limit).map(item => item[2]);
        const alias = places.data.aliases[key];
        if (alias && !broadOnly) ids = [alias, ...ids.filter(id => id !== alias)].slice(0, limit);
        return ids.map(id => ({ value: id, label: placeLabel(id), country: placeParts(id).country }));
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
        const isPlaces = picker.dataset.picker === 'places';
        const placesUrl = picker.closest('[data-locations]')?.dataset.locations;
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
            if (isPlaces && option.value && option.value !== 'other' && !option.tagName) {
                // Country and state IDs already have a native option, which also serves visitors without JavaScript.
                const native = [...select.options].find(item => item.value === option.value && !('dynamic' in item.dataset));
                select.querySelectorAll('option[data-dynamic]').forEach(node => node.remove());
                if (native) option = native;
            }
            if (isPlaces && option.value && option.value !== 'other' && !option.tagName) {
                const dynamic = new Option(option.label, option.value);
                dynamic.dataset.dynamic = '';
                dynamic.dataset.country = option.country || '';
                select.add(dynamic);
                option = dynamic;
            }
            select.value = option.value;
            select.dispatchEvent(new Event('change', { bubbles: true }));
            search.focus();
        }

        function candidates(query) {
            if (isPlaces) {
                const found = placeMatches(query);
                if (found.length || !query.includes(',')) return found;
                // Typed an unlisted town: offer its state or country so nothing is lost.
                return placeMatches(query.split(',').pop(), 2, true)
                    .map(place => ({ ...place, label: `Not listed? Use ${place.label}` }));
            }
            const key = matchKey(query.trim());
            const prefix = option => matchKey(option.textContent.trim()).startsWith(key)
                || matchKey(option.value) === key;
            return choices.filter(option => option.value && option.value !== 'other'
                && (prefix(option) || matchKey(option.textContent).includes(key)))
                .sort((a, b) => Number(prefix(b)) - Number(prefix(a)))
                .map(option => ({ option, value: option.value, label: option.textContent.trim(), dataset: option.dataset }));
        }

        function makeItem(match, selected) {
            const item = document.createElement('li');
            item.id = `${list.id}-${list.children.length}-${Math.random().toString(36).slice(2, 7)}`;
            item.setAttribute('role', 'option');
            item.setAttribute('aria-selected', String(selected));
            const dataset = match.dataset || { country: match.country };
            if (dataset.country) item.append(signupFlag(dataset));
            const text = document.createElement('span');
            text.textContent = match.label;
            item.append(text);
            item.addEventListener('mousedown', event => event.preventDefault());
            item.addEventListener('click', () => selectOption(match.option || match));
            return item;
        }

        function otherItems() {
            const other = choices.find(option => option.value === 'other');
            return other ? [makeItem({ option: other, value: 'other', label: other.textContent.trim() }, other.value === select.value)] : [];
        }

        function open(query = '') {
            if (isPlaces && !places.data) {
                status.textContent = 'Loading places…';
                list.hidden = true;
                loadPlaces(placesUrl).then(() => { if (editing || document.activeElement === search) open(search.value); })
                    .catch(() => {
                        status.textContent = 'Places could not load. Tell us below.';
                        list.replaceChildren(...otherItems());
                        list.hidden = false;
                    });
                return;
            }
            const key = matchKey(query.trim());
            if (isPlaces && !key) {
                list.hidden = true;
                status.textContent = 'Type a city, state or country';
                search.setAttribute('aria-expanded', 'false');
                return;
            }
            const matched = candidates(query);
            const shown = [...matched.map(match => makeItem(match, match.value === select.value))];
            if (!isPlaces || tellLabel) shown.push(...otherItems());
            if (!required && !key && select.value) {
                shown.unshift(makeItem({ option: choices[0], value: '', label: 'Clear selection' }, false));
            }
            list.replaceChildren(...shown);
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
        // Place, industry and role are required only when a hiring or layoff email is ticked
        // (same rule as the talent tracker form). The fold opens itself on an invalid field.
        const profileForm = panel.closest('form');
        const profileBoxes = profileForm
            ? [...profileForm.querySelectorAll('input[name=alt_list_layoff], input[name=alt_list_talent]')] : [];
        const profileSearches = pickers.filter(picker => picker !== otherPicker)
            .map(picker => picker.querySelector('[role=combobox]')).filter(Boolean);
        const syncProfileRequired = () => {
            const needed = profileBoxes.some(box => box.checked);
            for (const search of profileSearches) {
                search.required = needed;
                if (!needed) search.setCustomValidity('');
            }
        };
        for (const box of profileBoxes) box.addEventListener('change', syncProfileRequired);
        syncProfileRequired();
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
            item.dataset.key = key;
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

        const saved = JSON.parse(hidden.value);
        for (const choice of saved.filter(item => item.value === 'other')) {
            otherSelect.value = 'other';
            otherTell.value = choice.suggestion;
            addChip(readPicker(otherPicker));
        }
        const known = saved.filter(item => item.value && item.value !== 'other');
        // Keep saved places in the submitted JSON at once; names fill in when the file loads.
        for (const choice of known) addChip({ value: choice.value, suggestion: '', label: 'Saved place', country: '' });
        if (known.length) {
            loadPlaces(panel.dataset.locations).then(() => {
                for (const choice of known) {
                    const item = chips.querySelector(`li[data-key="${CSS.escape(choice.value)}"]`);
                    if (!item) continue;
                    const label = placeLabel(choice.value);
                    item.querySelector('span:not(.tit-signup-flag)').textContent = label;
                    item.querySelector('button').setAttribute('aria-label', `Remove ${label}`);
                    item.prepend(signupFlag({ country: placeParts(choice.value).country }));
                }
            }).catch(() => {});
        }
        otherSelect.value = '';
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
