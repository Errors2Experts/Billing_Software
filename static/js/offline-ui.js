/* Small local UI helpers */

document.addEventListener('click', function (event) {

    const toggle = event.target.closest(
        '[data-bs-toggle="collapse"]'
    );

    if (toggle) {

        const selector =
            toggle.getAttribute('data-bs-target') ||
            toggle.getAttribute('href');

        const panel = selector
            ? document.querySelector(selector)
            : null;

        if (panel) {
            panel.hidden = !panel.hidden;
        }

    }

    const dismiss = event.target.closest(
        '[data-bs-dismiss="alert"]'
    );

    if (dismiss) {

        const alert = dismiss.closest('.alert');

        if (alert) {
            alert.remove();
        }

    }

});