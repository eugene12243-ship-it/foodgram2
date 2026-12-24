import base64
import binascii
import uuid

from django.core.files.base import ContentFile
from rest_framework import serializers


class Base64ImageField(serializers.ImageField):
    """Картинка, переданная строкой data:image/<ext>;base64,<data>.

    При редактировании фронтенд присылает ссылку на уже загруженную картинку.
    Такое значение означает «не менять», поэтому поле пропускается.
    """

    def to_internal_value(self, data):
        if isinstance(data, str) and data.startswith('data:image'):
            header, _, encoded = data.partition(';base64,')
            extension = header.split('/')[-1]
            try:
                decoded = base64.b64decode(encoded, validate=True)
            except (binascii.Error, ValueError):
                raise serializers.ValidationError(
                    'Некорректная картинка в формате base64.'
                )
            data = ContentFile(
                decoded, name=f'{uuid.uuid4().hex}.{extension}'
            )
        elif (
            isinstance(data, str)
            and data
            and getattr(self.parent, 'instance', None) is not None
        ):
            raise serializers.SkipField()
        return super().to_internal_value(data)
