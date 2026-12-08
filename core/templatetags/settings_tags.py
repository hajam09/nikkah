from django import template
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from core.constants import SETTINGS_PANEL_SECTIONS

register = template.Library()


@register.simple_tag(takes_context=True)
def settings_navigation_list(context):
    request = context.get('request')
    activeUrlName = (
        request.resolver_match.view_name
        if request and request.resolver_match
        else None
    )

    sections = []

    for sectionId, heading, sectionIcon, links in SETTINGS_PANEL_SECTIONS:
        isActiveSection = any(
            urlName == activeUrlName for _, urlName, _ in links
        )

        sectionHeadingId = f'settings-heading-{sectionId}'
        sectionPanelId = f'settings-panel-{sectionId}'

        navLinks = format_html_join(
            '\n',
            '<a class="nav-link{}" href="{}"{}>'
            '<i class="{} me-2" aria-hidden="true"></i>'
            '<span>{}</span></a>',
            (
                (
                    ' active' if urlName == activeUrlName else '',
                    reverse(urlName),
                    ' aria-current="page"' if urlName == activeUrlName else '',
                    icon,
                    label,
                )
                for label, urlName, icon in links
            ),
        )

        sections.append(format_html(f'''
            <div class="accordion-item settings-nav-group">
                <h2 class="accordion-header" id="{sectionHeadingId}">
                    <button class="accordion-button{" " if isActiveSection else " collapsed"}"
                            type="button"
                            data-bs-toggle="collapse"
                            data-bs-target="#{sectionPanelId}"
                            aria-expanded="{"true" if isActiveSection else "false"}"
                            aria-controls="{sectionPanelId}">
                        <i class="{sectionIcon} me-2" aria-hidden="true"></i>
                        <span>{heading}</span>
                    </button>
                </h2>
                <div id="{sectionPanelId}"
                     class="accordion-collapse collapse{" show" if isActiveSection else ""}"
                     aria-labelledby="{sectionHeadingId}"
                     data-bs-parent="#settings-groups">
                    <div class="accordion-body">
                        <div class="nav nav-pills flex-column gap-1">
                            {navLinks}
                        </div>
                    </div>
                </div>
            </div>
        '''))

    return format_html(
        '<nav id="settings-groups" class="settings-nav accordion" aria-label="Settings">{}</nav>',
        format_html_join('\n', '{}', ((section,) for section in sections))
    )
