// The keyboard and the screen reader side of the site's dropdown lists, after the WAI-ARIA
// combobox pattern: the focus stays on the control, which names through `aria-activedescendant`
// the option the arrows reach. An `editable` control is a search field: she types, the options
// are its results. Spread it into a component's x-data, next to `x-ref="control"` and
// `x-ref="listbox"`; a click on an option is what picks it. A search shows what she chose in a
// chip whose cross carries `x-ref="chosenValue"`.
(() => {
    let lastOptionId = 0;

    window.combobox = ({ editable = false } = {}) => ({
        open: false,
        activeId: "",
        resultsMessage: "",
        typed: "",
        typedAt: 0,

        comboboxOptions() {
            return [...this.$refs.listbox.querySelectorAll("[role=option]")];
        },

        activeOption() {
            return this.comboboxOptions().find((option) => option.id === this.activeId) ?? null;
        },

        activate(option) {
            const previous = this.activeOption();
            previous?.removeAttribute("data-active");
            if (editable) previous?.setAttribute("aria-selected", "false");
            this.activeId = "";
            if (!option) return;
            option.id ||= `combobox-option-${++lastOptionId}`;
            option.setAttribute("data-active", "");
            if (editable) option.setAttribute("aria-selected", "true");
            option.scrollIntoView({ block: "nearest" });
            this.activeId = option.id;
        },

        move(step) {
            const options = this.comboboxOptions();
            if (!options.length) return;
            const index = options.indexOf(this.activeOption());
            if (index === -1) {
                this.activate(step > 0 ? options[0] : options[options.length - 1]);
                return;
            }
            this.activate(options[Math.min(Math.max(index + step, 0), options.length - 1)]);
        },

        reach(edge) {
            const options = this.comboboxOptions();
            this.activate(edge === "first" ? options[0] : options[options.length - 1]);
        },

        openList(then) {
            this.open = true;
            const chosen = this.comboboxOptions().find(
                (option) => option.getAttribute("aria-selected") === "true",
            );
            if (then === "chosen") this.activate(chosen ?? this.comboboxOptions()[0]);
            else if (then) this.reach(then);
            this.$nextTick(() => this.activeOption()?.scrollIntoView({ block: "nearest" }));
        },

        closeList() {
            this.open = false;
            this.activate(null);
        },

        // The search field disappears behind the chip: the focus would be lost with it.
        closeOnChoice() {
            this.closeList();
            this.resultsMessage = "";
            this.$nextTick(() => this.$refs.chosenValue.focus());
        },

        pickActive() {
            this.activeOption()?.click();
        },

        typeAhead(key) {
            const now = Date.now();
            this.typed = now - this.typedAt < 600 ? this.typed + key : key;
            this.typedAt = now;
            const plain = (text) =>
                text.normalize("NFD").replace(/\p{Diacritic}/gu, "").trim().toLowerCase();
            const typed = plain(this.typed);
            const match = this.comboboxOptions().find((option) =>
                plain(option.textContent).startsWith(typed),
            );
            if (match) this.activate(match);
        },

        announceResults() {
            const count = this.comboboxOptions().length;
            const more = this.$refs.listbox.querySelector("[hx-trigger*=intersect]");
            this.resultsMessage =
                count === 0
                    ? this.$refs.listbox.textContent.trim()
                    : `${more ? "Plus de " : ""}${count} résultat${count > 1 ? "s" : ""}`;
        },

        onComboboxKeydown(event) {
            if (editable) this.onSearchKeydown(event);
            else this.onSelectKeydown(event);
        },

        onSelectKeydown(event) {
            const { key, altKey, ctrlKey, metaKey } = event;
            if (!this.open) {
                const opening = {
                    ArrowDown: "chosen",
                    ArrowUp: "chosen",
                    Enter: "chosen",
                    " ": "chosen",
                    Home: "first",
                    End: "last",
                }[key];
                if (opening) {
                    event.preventDefault();
                    this.openList(opening);
                } else if (key.length === 1 && !ctrlKey && !metaKey && !altKey) {
                    this.openList();
                    this.typeAhead(key);
                }
                return;
            }
            if (key === "ArrowDown") this.move(1);
            else if (key === "ArrowUp" && altKey) this.pickActive();
            else if (key === "ArrowUp") this.move(-1);
            else if (key === "Home") this.reach("first");
            else if (key === "End") this.reach("last");
            else if (key === "PageDown") this.move(10);
            else if (key === "PageUp") this.move(-10);
            else if (key === "Enter" || key === " ") this.pickActive();
            else if (key === "Escape") this.closeList();
            else if (key === "Tab") {
                this.pickActive();
                this.closeList();
                return;
            } else if (key.length === 1 && !ctrlKey && !metaKey && !altKey) this.typeAhead(key);
            else return;
            event.preventDefault();
        },

        onSearchKeydown(event) {
            const { key } = event;
            if (key === "ArrowDown" || key === "ArrowUp") {
                event.preventDefault();
                if (!this.open) this.open = true;
                this.$nextTick(() => this.move(key === "ArrowDown" ? 1 : -1));
            } else if (key === "Enter" && this.open && this.activeOption()) {
                event.preventDefault();
                this.pickActive();
            } else if (key === "Escape" && this.open) {
                event.preventDefault();
                this.closeList();
            } else if (key === "Tab") {
                this.closeList();
            }
        },
    });
})();
