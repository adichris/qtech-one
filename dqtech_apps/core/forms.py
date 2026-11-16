from django import forms

class TextForm(forms.Form):
    body = forms.CharField(max_length=10000, widget=forms.Textarea(attrs={'rows': 4}), label='Message')
