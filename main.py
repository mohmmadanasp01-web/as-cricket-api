
package com.anas.ascricket

import android.app.Activity
import android.os.Bundle
import android.graphics.Color
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*
import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class MainActivity : Activity() {

    private val baseUrl = "https://as-cricket-api-1.onrender.com"

    private val bgColor = Color.rgb(10, 16, 31)
    private val cardColor = Color.rgb(20, 29, 49)
    private val orange = Color.rgb(255, 145, 40)
    private val blue = Color.rgb(45, 145, 255)
    private val white = Color.WHITE
    private val grey = Color.rgb(160, 172, 190)

    private val teams = listOf(
        "India",
        "Pakistan",
        "England",
        "Sri Lanka",
        "New Zealand",
        "Ireland",
        "Zimbabwe",
        "Bangladesh",
        "Australia",
        "Afghanistan"
    )

    private var selectedTeam = "India"
    private var currentPage = "home"
    private var currentTab = "live"

    private lateinit var root: LinearLayout
    private lateinit var content: LinearLayout
    private lateinit var bottomBar: LinearLayout
    private lateinit var titleText: TextView

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        showHome()
    }

    private fun background(color: Int, radius: Float): GradientDrawable {
        return GradientDrawable().apply {
            setColor(color)
            cornerRadius = radius
        }
    }

    private fun text(
        value: String,
        size: Float,
        color: Int = white,
        bold: Boolean = false
    ): TextView {
        return TextView(this).apply {
            text = value
            textSize = size
            setTextColor(color)
            if (bold) setTypeface(null, Typeface.BOLD)
            gravity = Gravity.CENTER_VERTICAL
        }
    }

    private fun button(
        value: String,
        selected: Boolean = false,
        onClick: () -> Unit
    ): TextView {
        return TextView(this).apply {
            text = value
            textSize = 13f
            setTextColor(if (selected) white else grey)
            gravity = Gravity.CENTER
            setPadding(18, 11, 18, 11)
            background = background(
                if (selected) orange else cardColor,
                30f
            )
            setOnClickListener { onClick() }
        }
    }

    private fun makeLayout(page: String) {
        currentPage = page

        root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setBackgroundColor(bgColor)
            layoutParams = ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        }

        val header = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(20, 18, 20, 14)
        }

        val logo = ImageView(this).apply {
            setImageResource(R.drawable.as_cricket_logo)
            scaleType = ImageView.ScaleType.FIT_CENTER
        }

        header.addView(
            logo,
            LinearLayout.LayoutParams(45, 45)
        )

        val heading = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(12, 0, 0, 0)
        }

        heading.addView(
            text("AS CRICKET", 19f, white, true)
        )

        heading.addView(
            text("CRICKET LIVE CENTER", 10f, grey, true)
        )

        header.addView(
            heading,
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        val refresh = TextView(this).apply {
            text = "⟳"
            textSize = 28f
            setTextColor(orange)
            gravity = Gravity.CENTER
            setOnClickListener {
                if (currentPage == "home") {
                    loadMatches("all", "live")
                } else if (currentPage == "team") {
                    loadMatches(selectedTeam, currentTab)
                }
            }
        }

        header.addView(refresh, LinearLayout.LayoutParams(40, 45))

        root.addView(header)

        val divider = View(this).apply {
            setBackgroundColor(Color.rgb(35, 47, 68))
        }

        root.addView(
            divider,
            LinearLayout.LayoutParams(-1, 1)
        )

        val scroll = ScrollView(this).apply {
            isFillViewport = true
        }

        content = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(16, 18, 16, 20)
        }

        scroll.addView(content)

        root.addView(
            scroll,
            LinearLayout.LayoutParams(0, 0, 1f)
        )

        createBottomBar()

        root.addView(bottomBar)

        setContentView(root)
    }

    private fun createBottomBar() {
        bottomBar = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
            setPadding(10, 10, 10, 12)
            setBackgroundColor(Color.rgb(15, 23, 40))
        }

        val teamButton = navItem("TEAMS", currentPage == "teams") {
            showTeams()
        }

        val homeButton = TextView(this).apply {
            text = "⌂"
            textSize = 28f
            setTextColor(white)
            gravity = Gravity.CENTER
            background = background(orange, 100f)
            elevation = 8f
            setOnClickListener {
                showHome()
            }
        }

        val profileButton = navItem("PROFILE", currentPage == "profile") {
            showProfile()
        }

        bottomBar.addView(
            teamButton,
            LinearLayout.LayoutParams(0, 52, 1f)
        )

        bottomBar.addView(
            homeButton,
            LinearLayout.LayoutParams(58, 58)
        )

        bottomBar.addView(
            profileButton,
            LinearLayout.LayoutParams(0, 52, 1f)
        )
    }

    private fun navItem(
        label: String,
        selected: Boolean,
        action: () -> Unit
    ): TextView {
        return TextView(this).apply {
            text = label
            textSize = 12f
            gravity = Gravity.CENTER
            setTextColor(if (selected) orange else grey)
            setTypeface(null, Typeface.BOLD)
            setOnClickListener { action() }
        }
    }

    // HOME: ALL COUNTRIES LIVE MATCHES

    private fun showHome() {
        makeLayout("home")

        content.addView(
            text("LIVE MATCH CENTER", 21f, white, true)
        )

        content.addView(
            text(
                "Live cricket matches from around the world",
                12f,
                grey
            )
        )

        addSpace(18)

        val liveLabel = TextView(this).apply {
            text = "●  LIVE NOW"
            textSize = 13f
            setTextColor(Color.rgb(255, 80, 80))
            setTypeface(null, Typeface.BOLD)
            setPadding(14, 10, 14, 10)
            background = background(cardColor, 12f)
        }

        content.addView(liveLabel)

        addSpace(12)

        loadMatches("all", "live")
    }

    // TEAMS PAGE

    private fun showTeams() {
        makeLayout("teams")

        content.addView(
            text("INTERNATIONAL TEAMS", 21f, white, true)
        )

        content.addView(
            text("Choose a team to explore matches", 12f, grey)
        )

        addSpace(18)

        val search = EditText(this).apply {
            hint = "Search team..."
            setHintTextColor(grey)
            setTextColor(white)
            textSize = 14f
            singleLine = true
            setPadding(16, 12, 16, 12)
            background = background(cardColor, 14f)
        }

        content.addView(
            search,
            LinearLayout.LayoutParams(-1, 52)
        )

        addSpace(15)

        val teamContainer = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }

        content.addView(teamContainer)

        fun displayTeams(query: String) {
            teamContainer.removeAllViews()

            val filtered = teams.filter {
                it.contains(query, ignoreCase = true)
            }

            if (filtered.isEmpty()) {
                teamContainer.addView(
                    text("No team found", 14f, grey)
                )
                return
            }

            filtered.forEach { team ->
                val card = LinearLayout(this).apply {
                    orientation = LinearLayout.HORIZONTAL
                    gravity = Gravity.CENTER_VERTICAL
                    setPadding(16, 15, 16, 15)
                    background = background(cardColor, 16f)
                    setOnClickListener {
                        selectedTeam = team
                        currentTab = "live"
                        showTeamDetail()
                    }
                }

                val flag = text(teamFlag(team), 27f)
                card.addView(flag)

                val name = text(team, 16f, white, true)
                name.setPadding(15, 0, 0, 0)

                card.addView(
                    name,
                    LinearLayout.LayoutParams(0, -2, 1f)
                )

                card.addView(
                    text("›", 28f, orange, true)
                )

                val params = LinearLayout.LayoutParams(-1, -2)
                params.bottomMargin = 10

                teamContainer.addView(card, params)
            }
        }

        search.addTextChangedListener(
            object : android.text.TextWatcher {
                override fun beforeTextChanged(
                    s: CharSequence?,
                    start: Int,
                    count: Int,
                    after: Int
                ) {}

                override fun onTextChanged(
                    s: CharSequence?,
                    start: Int,
                    before: Int,
                    count: Int
                ) {
                    displayTeams(s.toString())
                }

                override fun afterTextChanged(
                    s: android.text.Editable?
                ) {}
            }
        )

        displayTeams("")
    }

    // TEAM DETAIL PAGE

    private fun showTeamDetail() {
        makeLayout("team")

        content.addView(
            text(
                teamFlag(selectedTeam) + "  " + selectedTeam,
                24f,
                white,
                true
            )
        )

        content.addView(
            text("TEAM MATCH CENTER", 11f, grey, true)
        )

        addSpace(20)

        val tabs = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER
        }

        val live = button("LIVE", currentTab == "live") {
            currentTab = "live"
            showTeamDetail()
        }

        val recent = button("RECENT", currentTab == "recent") {
            currentTab = "recent"
            showTeamDetail()
        }

        val upcoming = button("UPCOMING", currentTab == "upcoming") {
            currentTab = "upcoming"
            showTeamDetail()
        }

        tabs.addView(
            live,
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        tabs.addView(
            recent,
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        tabs.addView(
            upcoming,
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        content.addView(tabs)

        addSpace(18)

        loadMatches(selectedTeam, currentTab)
    }

    // PROFILE PAGE

    private fun showProfile() {
        makeLayout("profile")

        addSpace(25)

        val logo = ImageView(this).apply {
            setImageResource(R.drawable.as_cricket_logo)
            scaleType = ImageView.ScaleType.FIT_CENTER
        }

        val logoBox = LinearLayout(this).apply {
            gravity = Gravity.CENTER
            addView(logo, LinearLayout.LayoutParams(105, 105))
        }

        content.addView(logoBox)

        addSpace(18)

        val heading = text("AS CRICKET", 23f, white, true)
        heading.gravity = Gravity.CENTER
        content.addView(heading)

        val sub = text("Your Cricket World", 13f, grey)
        sub.gravity = Gravity.CENTER
        content.addView(sub)

        addSpace(28)

        val info = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(18, 18, 18, 18)
            background = background(cardColor, 18f)
        }

        info.addView(text("APP INFORMATION", 14f, orange, true))
        addSpaceTo(info, 15)

        info.addView(text("App Name: AS CRICKET", 14f))
        addSpaceTo(info, 12)

        info.addView(text("Version: 1.0", 14f))
        addSpaceTo(info, 12)

        info.addView(text("Cricket Live Center", 14f, grey))

        content.addView(
            info,
            LinearLayout.LayoutParams(-1, -2)
        )
    }

    // API MATCH LOADING

    private fun loadMatches(team: String, category: String) {
        val loading = TextView(this).apply {
            text = "Loading matches..."
            textSize = 14f
            setTextColor(grey)
            gravity = Gravity.CENTER
            setPadding(10, 30, 10, 30)
        }

        content.addView(loading)

        val encodedTeam = URLEncoder.encode(team, "UTF-8")

        val path = when (category) {
            "recent" -> "/recent?team=$encodedTeam&days=2"
            "upcoming" -> "/upcoming?team=$encodedTeam&days=30"
            else -> "/live?team=$encodedTeam"
        }

        Thread {
            try {
                val connection = URL(baseUrl + path)
                    .openConnection() as HttpURLConnection

                connection.requestMethod = "GET"
                connection.connectTimeout = 15000
                connection.readTimeout = 15000

                val responseCode = connection.responseCode

                val stream = if (responseCode in 200..299) {
                    connection.inputStream
                } else {
                    connection.errorStream
                }

                val response = stream.bufferedReader().use {
                    it.readText()
                }

                connection.disconnect()

                runOnUiThread {
                    loading.visibility = View.GONE

                    if (responseCode !in 200..299) {
                        showMessage(
                            "Server error: $responseCode"
                        )
                    } else {
                        try {
                            val json = JSONObject(response)
                            val matches = json.optJSONArray("data")
                                ?: JSONArray()

                            if (matches.length() == 0) {
                                showMessage(
                                    when (category) {
                                        "live" -> "No live matches right now"
                                        "recent" -> "No recent matches found"
                                        else -> "No upcoming matches found"
                                    }
                                )
                            } else {
                                for (i in 0 until matches.length()) {
                                    val match = matches.optJSONObject(i)
                                    if (match != null) {
                                        addMatchCard(match)
                                    }
                                }
                            }
                        } catch (e: Exception) {
                            showMessage("Unable to read match data")
                        }
                    }
                }

            } catch (e: Exception) {
                runOnUiThread {
                    loading.visibility = View.GONE
                    showMessage("Internet connection error")
                }
            }
        }.start()
    }

    // MATCH CARD

    private fun addMatchCard(match: JSONObject) {
        val home = getTeamName(
            match,
            arrayOf("home", "home_team", "homeTeam", "team1")
        )

        val away = getTeamName(
            match,
            arrayOf("away", "away_team", "awayTeam", "team2")
        )

        val homeScore = getValue(
            match,
            arrayOf("home_score", "homeScore", "score_home")
        )

        val awayScore = getValue(
            match,
            arrayOf("away_score", "awayScore", "score_away")
        )

        val status = getValue(
            match,
            arrayOf("status", "match_status", "state")
        )

        val venue = getValue(
            match,
            arrayOf("venue", "ground", "location")
        )

        val date = getValue(
            match,
            arrayOf("date", "start_time", "match_date", "datetime")
        )

        val league = getValue(
            match,
            arrayOf("league_name", "series", "tournament", "competition")
        )

        val card = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(16, 16, 16, 16)
            background = background(cardColor, 18f)
        }

        val top = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        top.addView(
            text(
                if (league.isNotEmpty()) league else "CRICKET MATCH",
                11f,
                grey,
                true
            ),
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        val liveText = TextView(this).apply {
            text = status.ifEmpty { "MATCH" }
            textSize = 10f
            setTextColor(
                if (status.contains("live", true) ||
                    status.contains("progress", true)
                ) Color.rgb(255, 85, 85) else orange
            )
            setTypeface(null, Typeface.BOLD)
            gravity = Gravity.CENTER
        }

        top.addView(liveText)
        card.addView(top)

        addSpaceTo(card, 18)

        val teamsRow = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
            gravity = Gravity.CENTER_VERTICAL
        }

        val homeBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
        }

        homeBox.addView(
            text(teamFlag(home), 30f).apply {
                gravity = Gravity.CENTER
            }
        )

        homeBox.addView(
            text(home, 13f, white, true).apply {
                gravity = Gravity.CENTER
            }
        )

        homeBox.addView(
            text(homeScore.ifEmpty { "—" }, 14f, orange, true).apply {
                gravity = Gravity.CENTER
            }
        )

        val vs = TextView(this).apply {
            text = "VS"
            textSize = 15f
            setTextColor(blue)
            setTypeface(null, Typeface.BOLD)
            gravity = Gravity.CENTER
        }

        val awayBox = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
        }

        awayBox.addView(
            text(teamFlag(away), 30f).apply {
                gravity = Gravity.CENTER
            }
        )

        awayBox.addView(
            text(away, 13f, white, true).apply {
                gravity = Gravity.CENTER
            }
        )

        awayBox.addView(
            text(awayScore.ifEmpty { "—" }, 14f, orange, true).apply {
                gravity = Gravity.CENTER
            }
        )

        teamsRow.addView(
            homeBox,
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        teamsRow.addView(
            vs,
            LinearLayout.LayoutParams(45, -2)
        )

        teamsRow.addView(
            awayBox,
            LinearLayout.LayoutParams(0, -2, 1f)
        )

        card.addView(teamsRow)

        addSpaceTo(card, 15)

        val details = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
        }

        if (date.isNotEmpty()) {
            details.addView(
                text("◷  $date", 11f, grey)
            )
        }

        if (venue.isNotEmpty()) {
            details.addView(
                text("⌖  $venue", 11f, grey)
            )
        }

        card.addView(details)

        val params = LinearLayout.LayoutParams(-1, -2)
        params.bottomMargin = 14

        content.addView(card, params)
    }

    // JSON HELPERS

    private fun getValue(
        json: JSONObject,
        keys: Array<String>
    ): String {
        for (key in keys) {
            if (!json.has(key) || json.isNull(key)) continue

            val value = json.opt(key)

            if (value is JSONObject) {
                val nested = value.optString("name")
                if (nested.isNotEmpty()) return nested
            } else if (value is JSONArray) {
                continue
            } else {
                val result = value.toString()
                if (result.isNotEmpty() && result != "null") {
                    return result
                }
            }
        }

        return ""
    }

    private fun getTeamName(
        json: JSONObject,
        keys: Array<String>
    ): String {
        for (key in keys) {
            if (!json.has(key) || json.isNull(key)) continue

            val value = json.opt(key)

            if (value is JSONObject) {
                val name = value.optString("name")
                    .ifEmpty { value.optString("team_name") }

                if (name.isNotEmpty()) return name
            } else {
                val result = value.toString()
                if (result.isNotEmpty() && result != "null") {
                    return result
                }
            }
        }

        return "Team"
    }

    private fun teamFlag(team: String): String {
        return when {
            team.contains("India", true) -> "🇮🇳"
            team.contains("Pakistan", true) -> "🇵🇰"
            team.contains("England", true) -> "🏴"
            team.contains("Sri Lanka", true) -> "🇱🇰"
            team.contains("New Zealand", true) -> "🇳🇿"
            team.contains("Ireland", true) -> "🇮🇪"
            team.contains("Zimbabwe", true) -> "🇿🇼"
            team.contains("Bangladesh", true) -> "🇧🇩"
            team.contains("Australia", true) -> "🇦🇺"
            team.contains("Afghanistan", true) -> "🇦🇫"
            team.contains("South Africa", true) -> "🇿🇦"
            team.contains("West Indies", true) -> "🏏"
            else -> "🏏"
        }
    }

    private fun showMessage(message: String) {
        val messageView = TextView(this).apply {
            text = message
            textSize = 14f
            setTextColor(grey)
            gravity = Gravity.CENTER
            setPadding(12, 30, 12, 30)
        }

        content.addView(messageView)
    }

    private fun addSpace(height: Int) {
        val space = View(this)
        content.addView(
            space,
            LinearLayout.LayoutParams(1, height)
        )
    }

    private fun addSpaceTo(
        layout: LinearLayout,
        height: Int
    ) {
        val space = View(this)
        layout.addView(
            space,
            LinearLayout.LayoutParams(1, height)
        )
    }
}
