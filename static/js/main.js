
document.addEventListener("DOMContentLoaded", function () {

    

    const menuToggle = document.getElementById("menuToggle");
    const sidebar = document.getElementById("sidebar");

    if (menuToggle && sidebar) {

        menuToggle.addEventListener("click", function () {
            sidebar.classList.toggle("show");
        });

        document.addEventListener("click", function (event) {

            const insideSidebar = sidebar.contains(event.target);
            const menuClicked = menuToggle.contains(event.target);

            if (
                window.innerWidth <= 991 &&
                !insideSidebar &&
                !menuClicked
            ) {
                sidebar.classList.remove("show");
            }

        });

    }


        // Profile Dropdown
    const profileToggle = document.getElementById("profileToggle");
    const profileDropdown = document.getElementById("profileDropdown");

    if (profileToggle && profileDropdown) {

        profileToggle.addEventListener("click", function (event) {

            event.stopPropagation();

            const isHidden = profileDropdown.hidden;

            profileDropdown.hidden = !isHidden;

            profileToggle.setAttribute(
                "aria-expanded",
                String(isHidden)
            );

        });

        document.addEventListener("click", function (event) {

            if (
                !profileDropdown.contains(event.target) &&
                !profileToggle.contains(event.target)
            ) {
                profileDropdown.hidden = true;

                profileToggle.setAttribute(
                    "aria-expanded",
                    "false"
                );
            }

        });

    }



    const themeToggle = document.getElementById("themeToggle");

    function updateTheme() {

        if (!themeToggle) return;

        const darkMode = document.body.classList.contains("dark-mode");

        themeToggle.textContent = darkMode
            ? "Light mode"
            : "Dark mode";

    }

    const savedTheme = localStorage.getItem("billing-theme");

    if (savedTheme === "dark") {
        document.body.classList.add("dark-mode");
    }

    updateTheme();

    if (themeToggle) {

        themeToggle.addEventListener("click", function () {

            document.body.classList.toggle("dark-mode");

            const isDark = document.body.classList.contains("dark-mode");

            localStorage.setItem(
                "billing-theme",
                isDark ? "dark" : "light"
            );

            updateTheme();

        });

    }



    const navLinks = document.querySelectorAll(
        ".sidebar-navigation .nav-link"
    );

    navLinks.forEach(function (link) {

        link.addEventListener("click", function () {

            navLinks.forEach(function (item) {
                item.classList.remove("active");
            });

            link.classList.add("active");

            if (sidebar && window.innerWidth <= 991) {
                sidebar.classList.remove("show");
            }

        });

    });



    console.log("Billing Software main.js loaded successfully.");

});
