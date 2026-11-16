from django import forms
from pathlib import Path

class UploadForm(forms.Form):
    file = forms.FileField(label='File (PDF, text, CSV, PNG or JPEG; up to 10 MB)')

    def clean_file(self):
        file = self.cleaned_data['file']
        if file.size > 10 * 1024 * 1024:
            raise forms.ValidationError('The maximum upload size is 10 MB.')
        if Path(file.name).suffix.lower() not in {'.pdf', '.txt', '.csv', '.png', '.jpg', '.jpeg'}:
            raise forms.ValidationError('This file type is not supported.')
        return file
