/* ==========================================================================
   Cloud-Based Data Redundancy Removal System — Frontend Logic
   Progressive enhancement over server-rendered Flask templates.
   ========================================================================== */

(function () {
    "use strict";

    // Mirror of backend rules for instant feedback (backend remains authoritative).
    const EMAIL_REGEX = /^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$/;
    const NAME_REGEX = /^[A-Za-z][A-Za-z\s.\-']*$/;

    // State
    const activeLogPill = document.querySelector(".js-log-filter.active");
    let currentLogStatus = activeLogPill ? (activeLogPill.getAttribute("data-status") || "") : "";
    let pendingDeleteId = null;
    let searchTimer = null;

    // DOM References
    const form = document.getElementById("customerForm");
    const nameInput = document.getElementById("nameInput");
    const emailInput = document.getElementById("emailInput");
    const phoneInput = document.getElementById("phoneInput");
    const phoneCounter = document.getElementById("phoneCounter");
    const nameError = document.getElementById("nameError");
    const emailError = document.getElementById("emailError");
    const phoneError = document.getElementById("phoneError");
    const submitBtn = document.getElementById("submitBtn");
    const checkBtn = document.getElementById("checkBtn");
    const clearBtn = document.getElementById("clearBtn");
    const diagnosticBox = document.getElementById("diagnosticBox");
    const toastContainer = document.getElementById("toastContainer");
    const searchForm = document.getElementById("searchForm");
    const searchInput = document.getElementById("searchInput");
    const recordsTableBody = document.getElementById("recordsTableBody");
    const recordsSummary = document.getElementById("recordsSummary");
    const logsTableBody = document.getElementById("logsTableBody");
    const auditConflictsContainer = document.getElementById("auditConflictsContainer");
    const auditSimilarContainer = document.getElementById("auditSimilarContainer");
    const viewModal = document.getElementById("viewModal");
    const viewModalBody = document.getElementById("viewModalBody");
    const viewModalTitle = document.getElementById("viewModalTitle");
    const deleteModal = document.getElementById("deleteModal");
    const deleteModalText = document.getElementById("deleteModalText");
    const confirmDeleteBtn = document.getElementById("confirmDeleteBtn");

    function escapeHtml(value) {
        return String(value == null ? "" : value)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function showToast(message, type = "info") {
        const toast = document.createElement("div");
        toast.className = `toast toast-${type}`;
        toast.setAttribute("role", "status");

        const textSpan = document.createElement("span");
        textSpan.textContent = message;

        const closeBtn = document.createElement("button");
        closeBtn.type = "button";
        closeBtn.className = "alert-close";
        closeBtn.setAttribute("aria-label", "Dismiss notification");
        closeBtn.textContent = "\u00d7";
        closeBtn.addEventListener("click", () => toast.remove());

        toast.appendChild(textSpan);
        toast.appendChild(closeBtn);
        toastContainer.appendChild(toast);

        window.setTimeout(() => {
            if (toast.parentElement) toast.remove();
        }, 5500);
    }

    function setFieldState(input, errorEl, message) {
        errorEl.textContent = message || "";
        input.classList.remove("input-invalid", "input-valid");
        if (message) {
            input.classList.add("input-invalid");
        } else if (input.value.trim().length > 0) {
            input.classList.add("input-valid");
        }
    }

    function clearFieldErrors() {
        setFieldState(nameInput, nameError, "");
        setFieldState(emailInput, emailError, "");
        setFieldState(phoneInput, phoneError, "");
    }

    function updatePhoneCounter() {
        const len = phoneInput.value.trim().length;
        phoneCounter.textContent = `${len}/10 digits`;
    }

    function validateClientField(field) {
        if (field === "name") {
            const val = nameInput.value.trim().replace(/\s+/g, " ");
            if (!val) return setFieldState(nameInput, nameError, "Customer name cannot be empty."), false;
            if (val.length < 2) return setFieldState(nameInput, nameError, "Name must be at least 2 characters."), false;
            if (!NAME_REGEX.test(val)) return setFieldState(nameInput, nameError, "Use letters, spaces, dots, hyphens, or apostrophes only."), false;
            setFieldState(nameInput, nameError, "");
            return true;
        }
        if (field === "email") {
            const val = emailInput.value.trim().toLowerCase();
            if (!val) return setFieldState(emailInput, emailError, "Email address cannot be empty."), false;
            if (val.includes("..") || !EMAIL_REGEX.test(val)) return setFieldState(emailInput, emailError, "Enter a valid email address (e.g. user@example.com)."), false;
            setFieldState(emailInput, emailError, "");
            return true;
        }
        if (field === "phone") {
            const val = phoneInput.value.trim();
            if (!val) return setFieldState(phoneInput, phoneError, "Phone number cannot be empty."), false;
            if (!/^\d+$/.test(val)) return setFieldState(phoneInput, phoneError, "Phone number must contain digits only."), false;
            if (val.length !== 10) return setFieldState(phoneInput, phoneError, "Phone number must be exactly 10 digits."), false;
            if (val === "0000000000") return setFieldState(phoneInput, phoneError, "Phone number cannot be all zeros."), false;
            setFieldState(phoneInput, phoneError, "");
            return true;
        }
        return true;
    }

    function applyServerFieldErrors(fieldErrors) {
        if (!fieldErrors) return;
        if (fieldErrors.name) setFieldState(nameInput, nameError, fieldErrors.name);
        if (fieldErrors.email) setFieldState(emailInput, emailError, fieldErrors.email);
        if (fieldErrors.phone) setFieldState(phoneInput, phoneError, fieldErrors.phone);
    }

    function renderDiagnostic(result, isDryRun) {
        const prefix = isDryRun ? "Dry-Run Check" : "Submission Result";
        let cls = "diag-unique";
        let badgeCls = "badge-unique";
        let badgeLabel = "UNIQUE";

        if (result.status === "UNIQUE" && result.false_positive_avoided) {
            cls = "diag-fp";
            badgeCls = "badge-warning";
            badgeLabel = "UNIQUE \u2022 FP AVOIDED";
        } else if (result.status === "DUPLICATE") {
            cls = "diag-duplicate";
            badgeCls = "badge-duplicate";
            badgeLabel = "DUPLICATE BLOCKED";
        } else if (result.status === "REJECTED") {
            cls = "diag-rejected";
            badgeCls = "badge-rejected";
            badgeLabel = "INVALID / REJECTED";
        }

        const simPct = Math.round((result.similarity_score || 0) * 100);
        const metaLines = [];

        if (result.classification) {
            metaLines.push(`<div><strong>Classification:</strong> <span class="hash-code">${escapeHtml(result.classification)}</span></div>`);
        }
        if (result.cleaned && result.cleaned.record_hash) {
            metaLines.push(`<div><strong>SHA-256 Fingerprint:</strong> <span class="hash-code">${escapeHtml(result.cleaned.record_hash)}</span></div>`);
        }
        if (result.matched_customer) {
            const m = result.matched_customer;
            metaLines.push(
                `<div><strong>Closest/Matched Record:</strong> #${escapeHtml(m.id)} ${escapeHtml(m.name)} (${escapeHtml(m.email)}, ${escapeHtml(m.phone)}) &mdash; ${simPct}% name similarity</div>`
            );
        }
        if (isDryRun && result.status === "UNIQUE") {
            metaLines.push(`<div><em>Not saved yet. Click "Validate &amp; Store Record" to persist this record.</em></div>`);
        }

        diagnosticBox.className = `diagnostic-box ${cls}`;
        diagnosticBox.innerHTML = `
            <div class="diagnostic-head">
                <strong>${escapeHtml(prefix)}</strong>
                <span class="badge ${badgeCls}">${escapeHtml(badgeLabel)}</span>
            </div>
            <div>${escapeHtml(result.message)}</div>
            ${metaLines.length ? `<div class="diagnostic-meta">${metaLines.join("")}</div>` : ""}
        `;
        diagnosticBox.hidden = false;
    }

    function updateStatsUI(stats) {
        if (!stats) return;
        document.getElementById("statSubmitted").textContent = stats.total_submitted;
        document.getElementById("statUniqueStored").textContent = stats.total_unique_stored;
        document.getElementById("statDuplicates").textContent = stats.total_duplicates;
        document.getElementById("statRejected").textContent = stats.total_rejected;
        document.getElementById("statFpAvoided").textContent = stats.false_positives_avoided;
        document.getElementById("statUniqueEmails").textContent = stats.unique_emails;
        document.getElementById("statUniquePhones").textContent = stats.unique_phones;
        document.getElementById("statDupRate").textContent = `${stats.duplicate_rate}%`;
        document.getElementById("statDbSize").textContent = `${stats.db_size_kb} KB`;

        const legacyEl = document.getElementById("statLegacyConflicts");
        legacyEl.textContent = stats.legacy_exact_conflicts;
        legacyEl.classList.toggle("conflict", stats.legacy_exact_conflicts > 0);

        document.getElementById("barUnique").style.width = `${stats.unique_rate}%`;
        document.getElementById("barDuplicate").style.width = `${stats.duplicate_rate}%`;
        document.getElementById("barRejected").style.width = `${stats.rejection_rate}%`;
        document.getElementById("legendUniqueRate").textContent = `${stats.unique_rate}%`;
        document.getElementById("legendDupRate").textContent = `${stats.duplicate_rate}%`;
        document.getElementById("legendRejRate").textContent = `${stats.rejection_rate}%`;

        document.getElementById("tabCountRecords").textContent = stats.total_unique_stored;
        document.getElementById("tabCountLogs").textContent = stats.total_submitted;
    }

    function renderRecordsTable(customers) {
        document.getElementById("recordsSummary").textContent =
            `Showing ${customers.length} record${customers.length === 1 ? "" : "s"}`;

        if (!customers.length) {
            recordsTableBody.innerHTML = `<tr><td colspan="7" class="empty-cell">No customer records found.</td></tr>`;
            return;
        }

        recordsTableBody.innerHTML = customers.map((c) => `
            <tr data-record-id="${escapeHtml(c.id)}">
                <td><span class="id-chip">#${escapeHtml(c.id)}</span></td>
                <td><strong>${escapeHtml(c.name)}</strong></td>
                <td>${escapeHtml(c.email)}</td>
                <td>${escapeHtml(c.phone)}</td>
                <td><span class="hash-code" title="${escapeHtml(c.record_hash)}">${escapeHtml(String(c.record_hash || "").slice(0, 12))}...</span></td>
                <td>${escapeHtml(c.created_at)}</td>
                <td>
                    <div class="cell-actions">
                        <button type="button" class="btn btn-sm btn-icon-info js-view-record" data-id="${escapeHtml(c.id)}">View</button>
                        <button type="button" class="btn btn-sm btn-icon-danger js-delete-btn" data-id="${escapeHtml(c.id)}" data-name="${escapeHtml(c.name)}">Delete</button>
                    </div>
                </td>
            </tr>
        `).join("");
    }

    function renderLogsTable(logs) {
        if (!logs.length) {
            logsTableBody.innerHTML = `<tr><td colspan="6" class="empty-cell">No submission attempts match this filter.</td></tr>`;
            return;
        }

        logsTableBody.innerHTML = logs.map((log) => {
            let badge = `<span class="badge badge-rejected">REJECTED</span>`;
            if (log.status === "UNIQUE" && log.false_positive_avoided) {
                badge = `<span class="badge badge-warning">UNIQUE (FP Avoided)</span>`;
            } else if (log.status === "UNIQUE") {
                badge = `<span class="badge badge-unique">UNIQUE</span>`;
            } else if (log.status === "DUPLICATE") {
                badge = `<span class="badge badge-duplicate">DUPLICATE</span>`;
            }

            const simPct = Math.round((log.similarity_score || 0) * 100);
            return `
                <tr>
                    <td>${escapeHtml(log.created_at)}</td>
                    <td>${badge}</td>
                    <td><span class="hash-code">${escapeHtml(log.classification)}</span></td>
                    <td>
                        <strong>${escapeHtml(log.submitted_name)}</strong><br>
                        <span class="char-counter">${escapeHtml(log.submitted_email)} &bull; ${escapeHtml(log.submitted_phone)}</span>
                    </td>
                    <td>${simPct}%</td>
                    <td>${escapeHtml(log.message)}</td>
                </tr>
            `;
        }).join("");
    }

    function renderAudit(audit) {
        const conflicts = audit.exact_conflicts || [];
        const similars = audit.similar_distinct_pairs || [];

        const tabCount = document.getElementById("tabCountAudit");
        tabCount.textContent = conflicts.length;
        tabCount.classList.toggle("count-danger", conflicts.length > 0);

        const conflictBadge = document.getElementById("auditConflictBadge");
        conflictBadge.textContent = `${conflicts.length} conflict pair${conflicts.length === 1 ? "" : "s"}`;
        conflictBadge.className = `badge ${conflicts.length > 0 ? "badge-duplicate" : "badge-unique"}`;

        const simBadge = document.getElementById("auditSimilarBadge");
        simBadge.textContent = `${similars.length} pair${similars.length === 1 ? "" : "s"}`;

        if (!conflicts.length) {
            auditConflictsContainer.innerHTML = `<div class="muted-note">No exact email or phone conflicts found across all stored records. Database is clean.</div>`;
        } else {
            auditConflictsContainer.innerHTML = `<div class="audit-cards">${conflicts.map((pair) => `
                <div class="conflict-card">
                    <div class="diagnostic-head">
                        <strong>${escapeHtml((pair.reasons || []).join(", "))}</strong>
                        <span class="badge badge-duplicate">Exact Conflict</span>
                    </div>
                    <div class="conflict-pair">
                        <div class="conflict-record">
                            <strong>#${escapeHtml(pair.record_1.id)} ${escapeHtml(pair.record_1.name)}</strong>
                            <span>${escapeHtml(pair.record_1.email)}</span>
                            <span>${escapeHtml(pair.record_1.phone)}</span>
                            <button type="button" class="btn btn-sm btn-icon-danger js-audit-delete"
                                data-id="${escapeHtml(pair.record_1.id)}" data-name="${escapeHtml(pair.record_1.name)}">
                                Delete #${escapeHtml(pair.record_1.id)}
                            </button>
                        </div>
                        <div class="conflict-record">
                            <strong>#${escapeHtml(pair.record_2.id)} ${escapeHtml(pair.record_2.name)}</strong>
                            <span>${escapeHtml(pair.record_2.email)}</span>
                            <span>${escapeHtml(pair.record_2.phone)}</span>
                            <button type="button" class="btn btn-sm btn-icon-danger js-audit-delete"
                                data-id="${escapeHtml(pair.record_2.id)}" data-name="${escapeHtml(pair.record_2.name)}">
                                Delete #${escapeHtml(pair.record_2.id)}
                            </button>
                        </div>
                    </div>
                </div>
            `).join("")}</div>`;
        }

        if (!similars.length) {
            auditSimilarContainer.innerHTML = `<div class="muted-note">No look-alike name pairs detected among distinct records.</div>`;
        } else {
            auditSimilarContainer.innerHTML = `<div class="audit-cards">${similars.map((pair) => `
                <div class="conflict-card similar-card">
                    <div class="diagnostic-head">
                        <strong>${Math.round((pair.similarity_score || 0) * 100)}% Name Similarity</strong>
                        <span class="badge badge-warning">Distinct Contact</span>
                    </div>
                    <div class="conflict-pair">
                        <div class="conflict-record">
                            <strong>#${escapeHtml(pair.record_1.id)} ${escapeHtml(pair.record_1.name)}</strong>
                            <span>${escapeHtml(pair.record_1.email)}</span>
                            <span>${escapeHtml(pair.record_1.phone)}</span>
                        </div>
                        <div class="conflict-record">
                            <strong>#${escapeHtml(pair.record_2.id)} ${escapeHtml(pair.record_2.name)}</strong>
                            <span>${escapeHtml(pair.record_2.email)}</span>
                            <span>${escapeHtml(pair.record_2.phone)}</span>
                        </div>
                    </div>
                </div>
            `).join("")}</div>`;
        }
    }

    async function fetchJson(url, options) {
        const response = await fetch(url, options);
        const data = await response.json();
        return { ok: response.ok, status: response.status, data };
    }

    async function refreshAllData() {
        const query = encodeURIComponent(searchInput.value.trim());
        const logStatus = encodeURIComponent(currentLogStatus);

        const [statsRes, recordsRes, logsRes, auditRes] = await Promise.all([
            fetchJson("/api/stats"),
            fetchJson(`/api/customers?search=${query}`),
            fetchJson(`/api/logs?status=${logStatus}&limit=50`),
            fetchJson("/api/audit"),
        ]);

        if (statsRes.ok) updateStatsUI(statsRes.data);
        if (recordsRes.ok) renderRecordsTable(recordsRes.data.customers || []);
        if (logsRes.ok) renderLogsTable(logsRes.data.logs || []);
        if (auditRes.ok) renderAudit(auditRes.data);
    }

    async function handleCheckOnly() {
        clearFieldErrors();
        const payload = {
            name: nameInput.value,
            email: emailInput.value,
            phone: phoneInput.value,
        };

        checkBtn.disabled = true;
        try {
            const { data } = await fetchJson("/api/check", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            applyServerFieldErrors(data.field_errors);
            renderDiagnostic(data, true);
            if (data.status === "UNIQUE" && data.false_positive_avoided) {
                showToast("Dry-run: Unique (false positive avoided — distinct email & phone).", "warning");
            } else if (data.status === "UNIQUE") {
                showToast("Dry-run: Record looks unique and ready to store.", "success");
            } else if (data.status === "DUPLICATE") {
                showToast("Dry-run: Duplicate detected — submission would be blocked.", "danger");
            } else {
                showToast("Dry-run: Please fix validation errors.", "error");
            }
        } catch (_err) {
            showToast("Unable to reach server for redundancy check.", "error");
        } finally {
            checkBtn.disabled = false;
        }
    }

    async function handleSubmit(event) {
        event.preventDefault();
        clearFieldErrors();

        const payload = {
            name: nameInput.value,
            email: emailInput.value,
            phone: phoneInput.value,
        };

        submitBtn.disabled = true;
        try {
            const { data } = await fetchJson("/api/customers", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });

            applyServerFieldErrors(data.field_errors);
            renderDiagnostic(data, false);

            if (data.status === "UNIQUE") {
                const toastType = data.false_positive_avoided ? "warning" : "success";
                showToast(data.message, toastType);
                form.reset();
                updatePhoneCounter();
                clearFieldErrors();
            } else if (data.status === "DUPLICATE") {
                showToast(data.message, "danger");
            } else {
                showToast(data.message, "error");
            }

            // Always refresh live counts, table, logs, and audit after real submission.
            await refreshAllData();
        } catch (_err) {
            showToast("Server error while submitting record. Please try again.", "error");
        } finally {
            submitBtn.disabled = false;
        }
    }

    function openModal(modal) {
        modal.hidden = false;
        document.body.style.overflow = "hidden";
    }

    function closeModal(modal) {
        modal.hidden = true;
        document.body.style.overflow = "";
    }

    async function openViewModal(recordId) {
        viewModalTitle.textContent = `Record #${recordId} Details`;
        viewModalBody.innerHTML = `<p class="card-subtitle">Loading record details...</p>`;
        openModal(viewModal);

        try {
            const { ok, data } = await fetchJson(`/api/customers/${encodeURIComponent(recordId)}`);
            if (!ok) {
                viewModalBody.innerHTML = `<p>${escapeHtml(data.error || "Record not found.")}</p>`;
                return;
            }
            const c = data.customer;
            const related = c.related_records || [];

            const relatedHtml = related.length
                ? `<div class="related-list">
                    <strong>Related Records in Database (${related.length})</strong>
                    ${related.map((r) => `
                        <div class="related-item">
                            <div class="diagnostic-head">
                                <span><strong>#${escapeHtml(r.customer.id)} ${escapeHtml(r.customer.name)}</strong> (${escapeHtml(r.customer.email)} &bull; ${escapeHtml(r.customer.phone)})</span>
                                <span class="badge ${r.is_exact_conflict ? "badge-duplicate" : "badge-warning"}">${escapeHtml(r.reasons.join(", "))}</span>
                            </div>
                            <span class="char-counter">Name similarity: ${Math.round((r.similarity_score || 0) * 100)}%</span>
                        </div>
                    `).join("")}
                   </div>`
                : `<div class="related-list"><span class="char-counter">No conflicting or similar records found in the database.</span></div>`;

            viewModalBody.innerHTML = `
                <div class="detail-grid">
                    <div class="detail-label">Record ID</div>
                    <div><span class="id-chip">#${escapeHtml(c.id)}</span></div>
                    <div class="detail-label">Name</div>
                    <div><strong>${escapeHtml(c.name)}</strong></div>
                    <div class="detail-label">Email</div>
                    <div>${escapeHtml(c.email)}</div>
                    <div class="detail-label">Phone</div>
                    <div>${escapeHtml(c.phone)}</div>
                    <div class="detail-label">Created At</div>
                    <div>${escapeHtml(c.created_at)}</div>
                    <div class="detail-label">SHA-256 Hash</div>
                    <div><span class="hash-code">${escapeHtml(c.record_hash)}</span></div>
                </div>
                ${relatedHtml}
            `;
        } catch (_err) {
            viewModalBody.innerHTML = `<p>Failed to load record details.</p>`;
        }
    }

    function openDeleteModal(recordId, recordName) {
        pendingDeleteId = recordId;
        deleteModalText.textContent = `Are you sure you want to delete record #${recordId} (${recordName})?`;
        openModal(deleteModal);
    }

    async function confirmDelete() {
        if (!pendingDeleteId) return;
        confirmDeleteBtn.disabled = true;
        try {
            const { ok, data } = await fetchJson(`/api/customers/${encodeURIComponent(pendingDeleteId)}`, {
                method: "DELETE",
            });
            closeModal(deleteModal);
            if (ok) {
                showToast(data.message, "info");
                await refreshAllData();
            } else {
                showToast(data.error || "Could not delete record.", "error");
            }
        } catch (_err) {
            showToast("Server error while deleting record.", "error");
        } finally {
            confirmDeleteBtn.disabled = false;
            pendingDeleteId = null;
        }
    }

    // Event Bindings
    if (form) {
        form.addEventListener("submit", handleSubmit);
    }
    if (checkBtn) {
        checkBtn.addEventListener("click", handleCheckOnly);
    }
    if (clearBtn) {
        clearBtn.addEventListener("click", () => {
            form.reset();
            updatePhoneCounter();
            clearFieldErrors();
            diagnosticBox.hidden = true;
            nameInput.focus();
        });
    }

    nameInput.addEventListener("blur", () => validateClientField("name"));
    emailInput.addEventListener("blur", () => validateClientField("email"));
    phoneInput.addEventListener("input", () => {
        updatePhoneCounter();
        if (phoneInput.classList.contains("input-invalid")) {
            validateClientField("phone");
        }
    });
    phoneInput.addEventListener("blur", () => validateClientField("phone"));

    // Tab switching
    document.querySelectorAll(".tab-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const targetId = btn.getAttribute("data-tab");
            document.querySelectorAll(".tab-btn").forEach((b) => {
                b.classList.remove("active");
                b.setAttribute("aria-selected", "false");
            });
            document.querySelectorAll(".tab-panel").forEach((p) => p.classList.remove("active"));
            btn.classList.add("active");
            btn.setAttribute("aria-selected", "true");
            document.getElementById(targetId).classList.add("active");
        });
    });

    // Live search
    if (searchForm) {
        searchForm.addEventListener("submit", (e) => {
            e.preventDefault();
            refreshAllData();
        });
    }
    if (searchInput) {
        searchInput.addEventListener("input", () => {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(async () => {
                const { ok, data } = await fetchJson(`/api/customers?search=${encodeURIComponent(searchInput.value.trim())}`);
                if (ok) renderRecordsTable(data.customers || []);
            }, 220);
        });
    }

    // Log status filter pills
    document.querySelectorAll(".js-log-filter").forEach((pill) => {
        pill.addEventListener("click", async () => {
            document.querySelectorAll(".js-log-filter").forEach((p) => p.classList.remove("active"));
            pill.classList.add("active");
            currentLogStatus = pill.getAttribute("data-status") || "";
            const { ok, data } = await fetchJson(`/api/logs?status=${encodeURIComponent(currentLogStatus)}&limit=50`);
            if (ok) renderLogsTable(data.logs || []);
        });
    });

    // Delegated clicks for View, Delete, modal close, and flash dismiss buttons
    document.addEventListener("click", (event) => {
        const dismissBtn = event.target.closest(".js-dismiss-alert");
        if (dismissBtn && dismissBtn.parentElement) {
            dismissBtn.parentElement.remove();
            return;
        }

        const viewBtn = event.target.closest(".js-view-record");
        if (viewBtn) {
            openViewModal(viewBtn.getAttribute("data-id"));
            return;
        }

        const delBtn = event.target.closest(".js-delete-btn, .js-audit-delete");
        if (delBtn) {
            openDeleteModal(delBtn.getAttribute("data-id"), delBtn.getAttribute("data-name"));
            return;
        }

        const closeBtn = event.target.closest("[data-close-modal]");
        if (closeBtn) {
            const modalEl = document.getElementById(closeBtn.getAttribute("data-close-modal"));
            if (modalEl) closeModal(modalEl);
        }
    });

    // Intercept server-rendered delete forms to show confirmation modal
    document.addEventListener("submit", (event) => {
        const delForm = event.target.closest(".js-delete-form");
        if (delForm) {
            event.preventDefault();
            openDeleteModal(delForm.getAttribute("data-id"), delForm.getAttribute("data-name"));
        }
    });

    confirmDeleteBtn.addEventListener("click", confirmDelete);

    // Close modals on backdrop click or Escape key
    [viewModal, deleteModal].forEach((modal) => {
        modal.addEventListener("click", (e) => {
            if (e.target === modal) closeModal(modal);
        });
    });
    document.addEventListener("keydown", (e) => {
        if (e.key === "Escape") {
            if (!viewModal.hidden) closeModal(viewModal);
            if (!deleteModal.hidden) closeModal(deleteModal);
        }
    });

    // Initialize phone counter on load
    updatePhoneCounter();
})();
