(function () {
    function getCookie(name) {
        const cookie = document.cookie
            .split('; ')
            .find(function (value) {
                return value.startsWith(name + '=');
            });
        return cookie ? decodeURIComponent(cookie.split('=').slice(1).join('=')) : '';
    }

    function showMessage(message, isError) {
        const status = document.getElementById('shortlist-status');
        status.textContent = message;
        status.classList.remove('d-none', 'alert-success', 'alert-danger');
        status.classList.add(isError ? 'alert-danger' : 'alert-success');
    }

    document.addEventListener('click', function (event) {
        const button = event.target.closest('.shortlist-toggle');
        if (!button || button.disabled) {
            return;
        }

        button.disabled = true;
        fetch(button.dataset.shortlistUrl, {
            method: 'POST',
            headers: {
                'Accept': 'application/json',
                'X-CSRFToken': getCookie('csrftoken'),
            },
            mode: 'same-origin',
        })
            .then(function (response) {
                if (!response.ok) {
                    throw new Error('Could not update shortlist.');
                }
                return response.json();
            })
            .then(function (data) {
                button.dataset.shortlisted = data.shortlisted ? 'true' : 'false';
                button.setAttribute('aria-pressed', data.shortlisted ? 'true' : 'false');
                const label = data.shortlisted ? 'Remove from shortlist' : 'Add to shortlist';
                button.setAttribute('aria-label', label);
                button.setAttribute('title', label);
                const bookmark = button.querySelector('.bi-bookmark, .bi-bookmark-fill');
                bookmark.classList.toggle('bi-bookmark', !data.shortlisted);
                bookmark.classList.toggle('bi-bookmark-fill', data.shortlisted);
                showMessage(data.message, false);
            })
            .catch(function () {
                showMessage('Could not update shortlist. Please try again.', true);
            })
            .finally(function () {
                button.disabled = false;
            });
    });
})();
