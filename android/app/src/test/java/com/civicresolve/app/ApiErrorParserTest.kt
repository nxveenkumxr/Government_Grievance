package com.civicresolve.app

import com.civicresolve.app.data.model.ApiErrorParser
import org.junit.Assert.assertEquals
import org.junit.Test

class ApiErrorParserTest {

    @Test
    fun parse_returnsNormalizedMessage() {
        val json = """{"success":false,"status_code":400,"message":"email: Invalid email"}"""
        assertEquals("email: Invalid email", ApiErrorParser.parse(json, "Fallback"))
    }

    @Test
    fun parse_fallsBackOnEmptyOrInvalidJson() {
        assertEquals("Fallback", ApiErrorParser.parse(null, "Fallback"))
        assertEquals("Fallback", ApiErrorParser.parse("not-json", "Fallback"))
    }
}
