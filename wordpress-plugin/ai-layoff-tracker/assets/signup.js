/* Picker and chip controller adapted from S1 signup.js (b0c2996ea2bb7b46aaadffdba7ebcdbf2f83af8a). */
(() => {
    function initPlaces(panel) {
        const pickers = [...panel.querySelectorAll('[data-picker]')];
        const [main, otherPicker] = pickers;
        const other = panel.querySelector('[data-other]');
        const add = panel.querySelector('[data-add-place]');
        const chips = panel.querySelector('.tit-signup-chips');
        const result = panel.querySelector('.tit-signup-result');
        const hidden = panel.querySelector('[name=alt_other_places]');
        const selected = new Map();

        function flag(image, url) {
            image.hidden = !url;
            if (url) image.src = url;
            else image.removeAttribute('src');
        }

        function sync(picker) {
            const select = picker.querySelector('select');
            const tell = picker.querySelector('.tit-signup-tell');
            const input = tell.querySelector('input');
            const option = select.selectedOptions[0];
            const image = picker.querySelector('img');
            if (image) flag(image, option.dataset.flag);
            const custom = option.value === 'other';
            tell.hidden = !custom;
            input.disabled = !custom;
            input.required = custom && picker === main;
            if (!custom) input.value = '';
        }

        function read(picker) {
            const select = picker.querySelector('select');
            const option = select.selectedOptions[0];
            const input = picker.querySelector('.tit-signup-tell input');
            const suggestion = option.value === 'other' ? input.value.trim() : '';
            return { value: option.value, suggestion, label: suggestion || option.textContent.trim(), flag: option.dataset.flag };
        }

        for (const picker of pickers) {
            picker.querySelector('select').addEventListener('change', () => sync(picker));
            sync(picker);
        }

        function showOther(show) {
            add.setAttribute('aria-expanded', String(show));
            other.hidden = !show;
            if (show) otherPicker.querySelector('select').focus();
            else {
                otherPicker.querySelector('select').value = '';
                sync(otherPicker);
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
            if (choice.flag) {
                const image = document.createElement('img');
                image.alt = '';
                image.width = 20;
                image.height = 14;
                flag(image, choice.flag);
                item.append(image);
            }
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
            const choice = read(otherPicker);
            if (!choice.value || (choice.value === 'other' && !choice.suggestion)) {
                result.textContent = 'Choose a place or tell us which place to add.';
                otherPicker.querySelector(choice.value === 'other' ? 'input' : 'select').focus();
                return false;
            }
            if (!addChip(choice)) return false;
            result.textContent = '';
            showOther(false);
            add.focus();
            return true;
        }

        for (const choice of JSON.parse(hidden.value)) {
            const select = otherPicker.querySelector('select');
            select.value = choice.value;
            if (!select.value) continue;
            otherPicker.querySelector('input').value = choice.suggestion;
            addChip(read(otherPicker));
        }
        showOther(false);
        add.addEventListener('click', () => showOther(other.hidden));
        panel.querySelector('[data-save-place]').addEventListener('click', savePlace);
        const form = panel.closest('form');
        panel.addEventListener('invalid', () => {
            const details = panel.closest('details');
            if (details) details.open = true;
        }, true);
        form.addEventListener('submit', event => {
            if (!other.hidden && read(otherPicker).value && !savePlace()) event.preventDefault();
        });
        hidden.disabled = false;
        panel.hidden = false;
    }

    document.querySelectorAll('[data-alt-places][hidden]').forEach(initPlaces);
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
