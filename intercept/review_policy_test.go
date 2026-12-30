package intercept

import "testing"

func TestRequireReviewDenial(t *testing.T) {
	for _, action := range []string{"allow", "deny", "ask", "", "unexpected"} {
		for mask := 0; mask < 32; mask++ {
			enabled, profile, delivered := mask&1 != 0, mask&2 != 0, mask&4 != 0
			fallback, cancelled := mask&8 != 0, mask&16 != 0
			valid := action == "allow" || action == "deny" || action == "ask"
			want := enabled && !(mask == 7 && valid)
			if requireReviewDenial(enabled, profile, delivered, fallback, cancelled, action) != want {
				t.Fatalf("mask=%d action=%q want denial=%v", mask, action, want)
			}
		}
	}
}
