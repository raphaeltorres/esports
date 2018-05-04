import markdown
from django import template
from django.template.defaulttags import register

register = template.Library()

@register.simple_tag
def unicode_to_int_list(unicode_list):
    return [int(x) for x in unicode_list]


@register.filter
def markdown_to_html(value):
    return markdown.markdown(value, output_format="html5")


@register.filter(name='absolute_uri')
def absolute_uri(uri, request):
    return request.build_absolute_uri(uri)

@register.filter(name='get_item')
def get_item(dictionary, key):
    return dictionary.get(key)
