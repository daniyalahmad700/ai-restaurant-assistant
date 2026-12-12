(function () {
  "use strict";

  const STATUSES = ["New", "Preparing", "Delivered", "Cancelled"];
  const REFRESH_MS = 15000;

  const tbody = document.getElementById("ordersBody");
  const tableWrap = document.getElementById("tableWrap");
  const emptyState = document.getElementById("emptyState");
  const orderCount = document.getElementById("orderCount");
  const refreshPill = document.getElementById("refreshPill");
  const refreshBtn = document.getElementById("refreshBtn");
  const statTotal = document.getElementById("statTotal");
  const statNew = document.getElementById("statNew");
  const statPreparing = document.getElementById("statPreparing");
  const statRevenue = document.getElementById("statRevenue");

  let updating = false;

  function formatTime(iso) {
    const date = new Date(iso);
    if (isNaN(date.getTime())) {
      return iso || "";
    }
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function formatMoney(value) {
    return "PKR " + Number(value || 0).toLocaleString();
  }

  function setPill(text, isError) {
    refreshPill.textContent = text;
    refreshPill.style.color = isError ? "var(--danger)" : "";
    refreshPill.style.borderColor = isError ? "rgba(255,107,107,0.4)" : "";
  }

  function cell(label, className) {
    const td = document.createElement("td");
    td.setAttribute("data-label", label);
    if (className) {
      td.className = className;
    }
    return td;
  }

  function buildItemsCell(items) {
    const td = cell("Items");
    const list = document.createElement("ul");
    list.className = "items-list";

    if (!Array.isArray(items) || items.length === 0) {
      const li = document.createElement("li");
      li.textContent = "—";
      list.appendChild(li);
      return td;
    }

    items.forEach(function (item) {
      const li = document.createElement("li");
      const qty = item && item.qty != null ? item.qty : "?";
      const name = item && item.name ? item.name : "Item";
      li.textContent = qty + " × " + name;
      list.appendChild(li);
    });

    td.appendChild(list);
    return td;
  }

  function buildRow(order) {
    const tr = document.createElement("tr");

    const idCell = cell("Order", "order-id");
    idCell.textContent = "#" + order.id;
    tr.appendChild(idCell);

    const timeCell = cell("Time");
    timeCell.textContent = formatTime(order.created_at);
    tr.appendChild(timeCell);

    const custCell = cell("Customer", "cust");
    const custName = document.createElement("strong");
    custName.textContent = order.customer_name || "—";
    custCell.appendChild(custName);
    const custId = document.createElement("span");
    custId.textContent = "Order #" + order.id;
    custCell.appendChild(custId);
    tr.appendChild(custCell);

    const phoneCell = cell("Phone");
    phoneCell.textContent = order.phone || "—";
    tr.appendChild(phoneCell);

    const addrCell = cell("Address", "addr");
    addrCell.textContent = order.address || "—";
    tr.appendChild(addrCell);

    tr.appendChild(buildItemsCell(order.items));

    const totalCell = cell("Total", "total-cell");
    totalCell.textContent = formatMoney(order.total);
    tr.appendChild(totalCell);

    const statusCell = cell("Status");
    const select = document.createElement("select");
    select.className = "status-select";
    select.setAttribute("aria-label", "Order status");
    STATUSES.forEach(function (status) {
      const option = document.createElement("option");
      option.value = status;
      option.textContent = status;
      select.appendChild(option);
    });
    const current = STATUSES.indexOf(order.status) >= 0 ? order.status : "New";
    select.value = current;
    select.dataset.status = current;
    select.addEventListener("change", function () {
      updateStatus(order.id, select.value, select);
    });
    statusCell.appendChild(select);
    tr.appendChild(statusCell);

    return tr;
  }

  function render(orders) {
    const list = Array.isArray(orders) ? orders : [];

    tbody.innerHTML = "";
    list.forEach(function (order) {
      tbody.appendChild(buildRow(order));
    });

    const total = list.length;
    const newCount = list.filter(function (o) { return o.status === "New"; }).length;
    const preparing = list.filter(function (o) { return o.status === "Preparing"; }).length;
    const revenue = list
      .filter(function (o) { return o.status !== "Cancelled"; })
      .reduce(function (sum, o) { return sum + Number(o.total || 0); }, 0);

    statTotal.textContent = total;
    statNew.textContent = newCount;
    statPreparing.textContent = preparing;
    statRevenue.textContent = formatMoney(revenue);
    orderCount.textContent = total;

    tableWrap.hidden = total === 0;
    emptyState.hidden = total > 0;

    if (!updating) {
      const now = new Date().toLocaleTimeString(undefined, {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      });
      setPill("Updated " + now, false);
    }
  }

  async function loadOrders(manual) {
    if (manual) {
      setPill("Refreshing...", false);
    }
    try {
      const response = await fetch("/api/admin/orders", {
        headers: { Accept: "application/json" },
      });
      if (response.status === 401) {
        window.location.replace("/admin");
        return;
      }
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      const data = await response.json();
      render(data.orders);
    } catch (err) {
      setPill("Could not refresh. Retrying...", true);
    }
  }

  async function updateStatus(orderId, status, select) {
    if (updating) {
      return;
    }
    updating = true;
    select.disabled = true;
    const previous = select.dataset.status;
    setPill("Saving...", false);

    try {
      const response = await fetch("/api/admin/orders/" + orderId + "/status", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: status }),
      });
      if (response.status === 401) {
        window.location.replace("/admin");
        return;
      }
      if (!response.ok) {
        throw new Error("HTTP " + response.status);
      }
      select.dataset.status = status;
      select.style.color = "";
      updating = false;
      await loadOrders(false);
    } catch (err) {
      select.value = previous;
      select.dataset.status = previous;
      setPill("Status update failed. Try again.", true);
    } finally {
      updating = false;
      select.disabled = false;
    }
  }

  refreshBtn.addEventListener("click", function () {
    loadOrders(true);
  });

  setInterval(function () {
    const active = document.activeElement;
    if (updating || (active && active.tagName === "SELECT")) {
      return;
    }
    loadOrders(false);
  }, REFRESH_MS);

  loadOrders(true);
})();
