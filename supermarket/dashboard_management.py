from datetime import date

import streamlit as st

from supermarket.dashboard_common import audit, show_rows, submit_change
from supermarket.input_validation import parse_integer, validate_product_name


def _read_rows(rows, subject, activity, limit):
    audit(activity, "read", subject)
    st.caption(f"{len(rows):,} records")
    page_count = (len(rows) + limit - 1) // limit
    start = 0
    if page_count > 1:
        page = st.number_input("Page", min_value=1, max_value=page_count, step=1, key=f"read_{subject}")
        start = (page - 1) * limit
    show_rows(rows[start:start + limit], limit)


def _delete(activity, subject, identifier, operation, description):
    st.warning(description)
    with st.form(f"delete_{subject}_{identifier}"):
        confirmed = st.checkbox("I confirm deletion of the selected record.")
        submitted = st.form_submit_button("Delete record", type="primary")
    if submitted:
        if not confirmed:
            st.warning("Confirm deletion before submitting.")
            return
        submit_change(activity, "delete", subject, operation, "Record deleted.")


def _members(repository, activity, action, limit):
    members = [row["member_number"] for row in repository.list_members()]
    if action == "Read":
        _read_rows([{"member_number": member} for member in members], "member", activity, limit)
        return
    current = None
    if action != "Create":
        if not members:
            st.info("Add a member first.")
            return
        current = st.selectbox("Current member number", members)
    if action == "Delete":
        _delete(activity, "member", current, lambda: repository.delete_member(current),
                "Members linked to a basket must be reassigned or have their baskets removed first.")
        return
    with st.form(f"save_member_{current}"):
        value = st.text_input("New member number" if current is not None else "Member number",
                              value="" if current is None else str(current))
        submitted = st.form_submit_button("Save member", type="primary")
    if submitted:
        def save_member():
            number = parse_integer(value, "Member number")
            if current is None:
                repository.add_member(number)
            else:
                repository.update_member(current, number)

        submit_change(activity, action.lower(), "member", save_member, "Member saved.")


def _products(repository, activity, action, limit):
    rows = repository.list_items()
    if action == "Read":
        _read_rows(rows, "product", activity, limit)
        return
    products = {row["description"]: row["item_id"] for row in rows}
    current = None
    if action != "Create":
        if not products:
            st.info("Add a product first.")
            return
        current = st.selectbox("Current product", list(products))
    if action == "Delete":
        _delete(activity, "product", products[current], lambda: repository.delete_item(products[current]),
                "Remove the product from its baskets before deleting it.")
        return
    with st.form(f"save_product_{products.get(current)}"):
        value = st.text_input("Product name", value=current or "")
        submitted = st.form_submit_button("Save product", type="primary")
    if submitted:
        def save_product():
            name = validate_product_name(value)
            if current is None:
                repository.add_item(name)
            else:
                repository.update_item(products[current], name)

        submit_change(activity, action.lower(), "product", save_product, "Product saved.")


def _choose_basket(rows):
    if not rows:
        st.info("Add a basket first.")
        return None
    baskets = {row["basket_id"]: row for row in rows}
    return baskets[st.selectbox("Basket ID", list(baskets))]


def _baskets(repository, activity, action, limit):
    current = None
    if action != "Create":
        rows = repository.find_baskets()
        if action == "Read":
            _read_rows(rows, "basket", activity, limit)
            return
        current = _choose_basket(rows)
        if current is None:
            return
    if action == "Delete":
        identifier = current["basket_id"]
        _delete(activity, "basket", identifier, lambda: repository.delete_basket(identifier),
                "Deleting this basket also deletes its item rows.")
        return
    members = [row["member_number"] for row in repository.list_members()]
    if not members:
        st.info("Add a member before saving a basket.")
        return
    form_id = current["basket_id"] if current else "new"
    with st.form(f"save_basket_{form_id}"):
        index = members.index(current["member_number"]) if current and current["member_number"] in members else 0
        member = st.selectbox("Member number", members, index=index)
        day = st.text_input("Purchase date (YYYY-MM-DD)",
                            value=current["purchase_date"] if current else date.today().isoformat())
        submitted = st.form_submit_button("Save basket", type="primary")
    if submitted:
        def save_basket():
            if current is None:
                repository.add_basket(member, day.strip())
            else:
                repository.update_basket(current["basket_id"], member, day.strip())

        submit_change(activity, action.lower(), "basket", save_basket, "Basket saved.")


def _basket_items(repository, activity, action, limit):
    basket = _choose_basket(repository.find_baskets())
    if basket is None:
        return
    identifier = basket["basket_id"]
    rows = repository.list_basket_items(identifier)
    if action == "Read":
        _read_rows(rows, "basket_item", activity, limit)
        return
    if action == "Create":
        existing = {row["item_id"] for row in rows}
        products = [row for row in repository.list_items() if row["item_id"] not in existing]
        if not products:
            st.info("There are no additional products to add to this basket.")
            return
    else:
        products = rows
        if not products:
            st.info("This basket has no items.")
            return
    by_name = {row["description"]: row for row in products}
    selected = by_name[st.selectbox("Product", list(by_name))]
    item_id = selected["item_id"]
    if action == "Delete":
        _delete(activity, "basket_item", f"{identifier}_{item_id}",
                lambda: repository.delete_basket_item(identifier, item_id),
                "This removes the product and its quantity from this basket.")
        return
    with st.form(f"save_item_{identifier}_{item_id}"):
        value = st.text_input("Quantity", value=str(selected.get("quantity", 1)))
        submitted = st.form_submit_button("Save basket item", type="primary")
    if submitted:
        def save_basket_item():
            quantity = parse_integer(value, "Quantity")
            if action == "Create":
                repository.add_basket_item(identifier, item_id, quantity)
            else:
                repository.update_basket_item(identifier, item_id, quantity)

        submit_change(activity, action.lower(), "basket_item", save_basket_item, "Basket item saved.")


def management_page(repository, activity, config):
    pages = {"Members": _members, "Products": _products, "Baskets": _baskets, "Basket items": _basket_items}
    entity = st.selectbox("Record type", list(pages))
    action = st.radio("Action", ("Read", "Create", "Update", "Delete"), horizontal=True)
    pages[entity](repository, activity, action, config.preview_rows)
