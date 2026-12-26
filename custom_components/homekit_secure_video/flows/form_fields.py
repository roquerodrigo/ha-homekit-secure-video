"""Shape of the fields the forms are built from."""

import probatio
from homeassistant.helpers import selector

type FormField = (
    selector.BooleanSelector
    | selector.EntitySelector
    | selector.NumberSelector
    | selector.SelectSelector
)
type FormFields = dict[probatio.Marker, FormField]
