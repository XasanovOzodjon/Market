from decimal import Decimal
from django.core.exceptions import ValidationError
from django.utils.translation import gettext as _
from apps.catalog.models import Product
from apps.shops.models import Shop


class Cart:
    SESSION_KEY = "market_cart"

    def __init__(self, request):
        self.session = request.session
        cart = self.session.get(self.SESSION_KEY)
        if not isinstance(cart, dict):
            cart = {"shop_id": None, "items": {}}
            self.session[self.SESSION_KEY] = cart
        self.cart = cart

    def save(self):
        self.session[self.SESSION_KEY] = self.cart
        self.session.modified = True

    def clear(self):
        self.cart = {"shop_id": None, "items": {}}
        self.save()

    def shop(self):
        shop_id = self.cart.get("shop_id")
        if not shop_id:
            return None
        return Shop.objects.filter(pk=shop_id).first()

    def add(self, product: Product, qty: int = 1):
        qty = max(1, int(qty))
        if not product.is_active or not product.shop.is_active:
            raise ValidationError(_("Tovar hozircha sotuvda emas."))
        if product.stock < qty:
            raise ValidationError(_("Omborda yetarli tovar yo'q."))

        current_shop_id = self.cart.get("shop_id")
        if current_shop_id and current_shop_id != product.shop_id and self.cart["items"]:
            raise ValidationError(
                _(
                    "Bir buyurtmada faqat bitta do'kon tovarlari bo'lishi mumkin. "
                    "Yangi do'kondan olish uchun avval savatni tozalang."
                )
            )

        self.cart["shop_id"] = product.shop_id
        pid = str(product.id)
        new_qty = self.cart["items"].get(pid, 0) + qty
        if new_qty > product.stock:
            raise ValidationError(
                _("Omborda faqat %(count)s dona qolgan.") % {"count": product.stock}
            )
        self.cart["items"][pid] = new_qty
        self.save()

    def update(self, product_id: int, qty: int):
        pid = str(product_id)
        qty = int(qty)
        if pid not in self.cart["items"]:
            return
        if qty <= 0:
            self.remove(product_id)
            return
        product = Product.objects.filter(pk=product_id, is_active=True).first()
        if not product:
            self.remove(product_id)
            return
        if qty > product.stock:
            raise ValidationError(
                _("Omborda faqat %(count)s dona qolgan.") % {"count": product.stock}
            )
        self.cart["items"][pid] = qty
        self.save()

    def remove(self, product_id: int):
        pid = str(product_id)
        if pid in self.cart["items"]:
            del self.cart["items"][pid]
            if not self.cart["items"]:
                self.cart["shop_id"] = None
            self.save()

    def items(self):
        pids = [int(k) for k in self.cart["items"].keys()]
        if not pids:
            return []
        products = {
            p.id: p
            for p in Product.objects.filter(id__in=pids, is_active=True).select_related("shop")
        }
        result = []
        for pid_str, qty in list(self.cart["items"].items()):
            product = products.get(int(pid_str))
            if not product:
                continue
            line_total = Decimal(product.sale_price) * qty
            result.append(
                {
                    "product": product,
                    "qty": qty,
                    "price": product.sale_price,
                    "line_total": line_total,
                    "is_cashback_package": product.is_cashback_package,
                    "weight_grams": product.weight_grams * qty,
                }
            )
        return result

    def count(self) -> int:
        return sum(self.cart["items"].values())

    def total_price(self) -> Decimal:
        return sum((i["line_total"] for i in self.items()), Decimal("0"))

    def package_total(self) -> Decimal:
        return sum(
            (i["line_total"] for i in self.items() if i["is_cashback_package"]),
            Decimal("0"),
        )

    def total_weight(self) -> int:
        return sum(i["weight_grams"] for i in self.items())
