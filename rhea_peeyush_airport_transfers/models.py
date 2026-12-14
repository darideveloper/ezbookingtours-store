from django.db import models
from django.utils import timezone


class Sale(models.Model):
    name = models.CharField(
        max_length=150,
        verbose_name='Nombre',
        db_index=True,
        default=''
    )
    last_name = models.CharField(
        max_length=150,
        verbose_name='Apellido',
        db_index=True,
        default=''
    )
    sale_datetime = models.DateTimeField(
        verbose_name='Fecha de venta',
        db_index=True,
        default=timezone.now
    )
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Precio',
        default=0
    )
    vip_code = models.CharField(
        max_length=150,
        verbose_name='Código VIP',
        db_index=True,
        default=''
    )
    is_paid = models.BooleanField(
        verbose_name='Pagado',
        default=False
    )
    phone = models.CharField(
        max_length=150,
        verbose_name='Teléfono',
        db_index=True,
        default=''
    )
    email = models.EmailField(
        verbose_name='Email',
        default=''
    )
    stripe_data = models.JSONField(
        verbose_name='Datos de Stripe',
        default=dict,
        blank=True,
        null=True
    )
    transport_type = models.CharField(
        max_length=150,
        verbose_name='Tipo de transporte',
        db_index=True,
        default=''
    )
    hotel = models.CharField(
        max_length=150,
        verbose_name='Hotel',
        db_index=True,
        default=''
    )
    arriving_date = models.DateField(
        verbose_name='Fecha de llegada',
        db_index=True,
        blank=True,
        null=True
    )
    departing_date = models.DateField(
        verbose_name='Fecha de salida',
        db_index=True,
        blank=True,
        null=True
    )
    passengers = models.IntegerField(
        verbose_name='Pasajeros',
        default=1,
        blank=True
    )
    arriving_time = models.TimeField(
        verbose_name='Hora de llegada',
        blank=True,
        null=True
    )
    arriving_airline = models.CharField(
        max_length=150,
        verbose_name='Aerolínea de llegada',
        default='',
        blank=True
    )
    arriving_flight = models.CharField(
        max_length=150,
        verbose_name='Vuelo de llegada',
        default='',
        blank=True
    )
    departing_time = models.TimeField(
        verbose_name='Hora de salida',
        blank=True,
        null=True
    )
    departing_airline = models.CharField(
        max_length=150,
        verbose_name='Aerolínea de salida',
        default='',
        blank=True
    )
    departing_flight = models.CharField(
        max_length=150,
        verbose_name='Vuelo de salida',
        default='',
        blank=True
    )

    def __str__(self):
        return f"{self.name} {self.last_name} - {self.sale_datetime}"

    class Meta:
        verbose_name_plural = "Ventas"
        verbose_name = "Venta"


class VipCode(models.Model):
    value = models.CharField(
        max_length=150,
        verbose_name='Valor',
        db_index=True,
        default='',
        unique=True
    )
    enabled = models.BooleanField(
        verbose_name='Habilitado',
        default=False
    )

    def __str__(self):
        return self.value

    class Meta:
        verbose_name_plural = "Códigos VIP"
        verbose_name = "Código VIP"


class Hotel(models.Model):
    name = models.CharField(
        max_length=150,
        verbose_name='Nombre del hotel',
        db_index=True,
        default='',
        unique=True
    )
    extra_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Precio extra',
        default=0
    )

    def __str__(self):
        return f"{self.name} - {self.extra_price}"

    class Meta:
        verbose_name_plural = "Hotel"
        verbose_name = "Hotel"


class Transport(models.Model):
    key = models.CharField(
        max_length=150,
        verbose_name='Clave',
        db_index=True,
        help_text='Clave del transporte',
        default='',
        unique=True
    )
    name = models.CharField(
        max_length=150,
        verbose_name='Nombre',
        db_index=True,
        help_text='Nombre del transporte',
        default='',
        unique=True
    )
    price = models.FloatField(
        verbose_name='Precio',
        help_text='Precio del transporte',
        default=0.0
    )
    by_default = models.BooleanField(
        verbose_name='Por defecto',
        help_text='Transporte por defecto',
        default=False
    )

    def __str__(self):
        if self.by_default:
            return f"{self.name} ({self.price}) (Por defecto)"
        return f"{self.name} ({self.price})"

    class Meta:
        verbose_name_plural = "Transportes"
        verbose_name = "Transporte"


class FreeDaysCategory(models.Model):
    name = models.CharField(
        max_length=150,
        verbose_name='Nombre',
        db_index=True,
        help_text='Nombre de la categoría',
        default='',
        unique=True
    )

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Categoria de días gratis"
        verbose_name = "Categoria de días gratis"


class FreeDays(models.Model):
    date = models.DateField(
        verbose_name='Fecha',
        db_index=True,
        help_text='Fecha de día gratis',
        default=timezone.now
    )
    category = models.ForeignKey(
        FreeDaysCategory,
        verbose_name='Categoría',
        db_index=True,
        help_text='Categoría de día gratis',
        on_delete=models.CASCADE
    )

    def __str__(self):
        return f"{self.date} - {self.category}"

    class Meta:
        verbose_name_plural = "Días gratis"
        verbose_name = "Día gratis"
