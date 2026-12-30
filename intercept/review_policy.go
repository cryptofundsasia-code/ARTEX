package intercept

// requireReviewDenial applies only to the fallback judge. An explicitly
// disabled judge leaves existing deterministic rules in control.
func requireReviewDenial(enabled, profileOK, delivered, fallback, cancelled bool, action string) bool {
	if !enabled {
		return false
	}
	if !profileOK || !delivered || fallback || cancelled {
		return true
	}
	switch action {
	case "allow", "ask", "deny":
		return false
	default:
		return true
	}
}
