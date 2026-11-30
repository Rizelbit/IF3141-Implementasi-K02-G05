/** @odoo-module **/
import { registry } from "@web/core/registry";
import { listView } from "@web/views/list/list_view";
import { ListController } from "@web/views/list/list_controller";
import { onMounted, onWillUnmount } from "@odoo/owl";

// Independent polling in each browser session. No bus/websocket deployment
// requirement. Do not reload an edited record or overlapping RPC requests.
export class MoyanQueueController extends ListController {
    setup() {
        super.setup();
        this.moyanAlive = false;
        this.moyanBusy = false;
        onMounted(() => {
            this.moyanAlive = true;
            this.moyanTimer = setInterval(async () => {
                if (!this.moyanAlive || this.moyanBusy || document.hidden || this.model.root.editedRecord) return;
                this.moyanBusy = true;
                try {
                    await this.model.root.load();
                    if (this.moyanAlive) this.render();
                } catch (error) {
                    // Next scheduled load retries; user actions still show normal RPC errors.
                    console.warn("Kopi Moyan: queue refresh failed", error.message);
                } finally {
                    this.moyanBusy = false;
                }
            }, 5000);
        });
        onWillUnmount(() => {
            this.moyanAlive = false;
            clearInterval(this.moyanTimer);
        });
    }
}
registry.category("views").add("moyan_queue", { ...listView, Controller: MoyanQueueController });
