package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ReflexFuelTest {
    private fun answer(request: String) = Reflexes.read(request, null, emptyList())
    private val note = "Fuel only, excluding time and wear."
    private val trip = "How much fuel for 412 km at 7.5 litres per 100 km"
    private val priced = Move.Tell("30.9 litres, costing 58.68. $note")
    private val detour = "km extra to save 10 cents a litre on 40 litres at 8 L/100 km and 1.899 a litre?"

    @Test fun tripWithAndWithoutPrice() {
        assertEquals(Move.Tell("30.9 litres. $note"), answer("$trip?"))
        assertEquals(priced, answer("$trip at 1.899 a litre?"))
        assertEquals(priced, answer("How much fuel for 412 km at 7.5 L/100 km at \$1.899 per liter?"))
        assertEquals(Move.Tell("7.8 litres. $note"), answer("How much fuel for 100 km at 30 US mpg?"))
        assertEquals(Move.Tell("9.4 litres. $note"), answer("How much fuel for 100 km at 30 UK mpg?"))
    }

    @Test fun explicitCentsGiveTheSameCost() {
        assertEquals(priced, answer("How much fuel for 412 km at 7.5 liters per 100 at 189.9 cents a litre?"))
    }

    @Test fun shortDetourSavesMoney() {
        assertEquals(Move.Tell("Yes, it's worth it. Net saving of 2.48. $note"),
            answer("Is it worth driving 10 $detour"))
    }

    @Test fun longDetourCostsMore() {
        assertEquals(Move.Tell("No, it's not worth it. Net loss of 2.08. $note"),
            answer("Is it worth driving 40 $detour"))
    }

    @Test fun ambiguousGallonsAndPricesAreNotGuessed() {
        assertNull(ReflexFuel.read("How much fuel for 412 km at 30 mpg?"))
        assertNull(ReflexFuel.read("$trip at 189.9 a litre?"))
        assertNull(ReflexFuel.read("$trip at 189.9"))
    }

    @Test fun placeSearchIsLeftAlone() {
        assertNull(ReflexFuel.read("Find the cheapest diesel near me"))
    }
}
