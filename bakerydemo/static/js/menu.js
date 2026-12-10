/*
 * 모바일 메뉴(☰) 접기와 드롭다운 토글.
 * 지원이 끝난 jQuery 1.12.4 + bootstrap.js 3.3.7 의 collapse·dropdown 동작을 대신한다.
 * 마크업(data-toggle, data-target, .in, .open, .collapsed)과 Bootstrap 3 CSS는 그대로 쓴다.
 */
(function () {
    'use strict';

    function toggleCollapse(button) {
        var target = document.querySelector(button.getAttribute('data-target'));
        if (!target) {
            return;
        }
        var open = target.classList.toggle('in');
        button.classList.toggle('collapsed', !open);
        button.setAttribute('aria-expanded', open ? 'true' : 'false');
        target.setAttribute('aria-expanded', open ? 'true' : 'false');
    }

    function closeDropdowns(except) {
        document.querySelectorAll('[data-toggle="dropdown"]').forEach(function (toggle) {
            var parent = toggle.parentElement;
            if (parent === except) {
                return;
            }
            parent.classList.remove('open');
            toggle.setAttribute('aria-expanded', 'false');
        });
    }

    function toggleDropdown(toggle) {
        var parent = toggle.parentElement;
        var willOpen = !parent.classList.contains('open');
        closeDropdowns(parent);
        parent.classList.toggle('open', willOpen);
        toggle.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
    }

    document.addEventListener('click', function (event) {
        var collapse = event.target.closest('[data-toggle="collapse"]');
        if (collapse) {
            event.preventDefault();
            toggleCollapse(collapse);
            return;
        }
        var dropdown = event.target.closest('[data-toggle="dropdown"]');
        if (dropdown) {
            event.preventDefault();
            toggleDropdown(dropdown);
            return;
        }
        closeDropdowns(null);
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape') {
            closeDropdowns(null);
        }
    });
}());
