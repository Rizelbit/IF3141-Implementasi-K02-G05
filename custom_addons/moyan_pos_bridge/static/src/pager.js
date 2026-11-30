/** @odoo-module **/
import { patch } from "@web/core/utils/patch";
import { Order } from "@point_of_sale/app/store/models";
import { ProductScreen } from "@point_of_sale/app/screens/product_screen/product_screen";
import { PaymentScreen } from "@point_of_sale/app/screens/payment_screen/payment_screen";
import { NumberPopup } from "@point_of_sale/app/utils/input_popups/number_popup";
import { ErrorPopup } from "@point_of_sale/app/errors/popups/error_popup";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { Component } from "@odoo/owl";

patch(Order.prototype, {
    export_as_JSON() { return {...super.export_as_JSON(...arguments), moyan_pager: this.moyan_pager || ""}; },
    init_from_JSON(json) { super.init_from_JSON(...arguments); this.moyan_pager = json.moyan_pager || ""; },
    export_for_printing() { return {...super.export_for_printing(...arguments), moyan_pager: this.moyan_pager || ""}; },
});
export class MoyanPagerButton extends Component {
    static template = "moyan_pos_bridge.PagerButton";
    setup() { this.pos = usePos(); this.popup = useService("popup"); }
    async onClick() {
        const {confirmed, payload} = await this.popup.add(NumberPopup, {title: "Nomor pager (01–99)", startingValue: this.pos.get_order().moyan_pager || ""});
        if (confirmed && /^\d{1,2}$/.test(String(payload)) && Number(payload) >= 1) {
            this.pos.get_order().moyan_pager = String(Number(payload)).padStart(2, "0");
            this.render();
        }
    }
}
ProductScreen.addControlButton({component: MoyanPagerButton, condition() { return this.pos.config.moyan_bridge; }});
patch(PaymentScreen.prototype, {
    async validateOrder() {
        if (this.pos.config.moyan_bridge) {
            const order = this.currentOrder;
            if (!/^\d{2}$/.test(order.moyan_pager || "") || !Number(order.moyan_pager)) {
                await this.popup.add(ErrorPopup, {title: "Pager wajib", body: "Isi pager 01–99 pada layar produk."});
                return;
            }
            if (Math.abs(order.get_total_paid() - order.get_total_with_tax()) > this.pos.currency.rounding / 2) {
                await this.popup.add(ErrorPopup, {title: "Uang pas", body: "Nominal pembayaran harus sama dengan tagihan."});
                return;
            }
        }
        return super.validateOrder(...arguments);
    },
});
