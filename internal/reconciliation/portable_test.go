package reconciliation

import (
	"crypto/sha256"
	"flag"
	"fmt"
	"io"
	"os"
	"testing"
)

var portableCases = []struct{ name, pin string }{
	{"independent-0.json", "5bd0ff34ec416569e7ff0cf93a6efe8758b855364243cc983319b204d0530051"},
	{"independent-5.json", "70a6a205738f3cbc8975827cda27c3f99918b6b9f31d063423bbb0cf0eadc6c4"},
	{"parent-0.json", "843832792af7d3c4b324403b8cc621189bb613d7b5a5ab89943015ae405606fc"},
	{"parent-5.json", "0ff01972aa24bff749bb91d76a31ec639ad67bc385c6b50521c71b91f90ddc75"},
}

var presentation = flag.String("sf30b-case", "", "isolated synthetic presentation on stdin")

func TestIsolatedPresentation(t *testing.T) {
	if *presentation == "" {
		t.Skip("run via tools.sf30.test_writer_paths")
	}
	var pin string
	for _, tc := range portableCases {
		if tc.name == *presentation {
			pin = tc.pin
		}
	}
	raw, err := io.ReadAll(io.LimitReader(os.Stdin, (64<<10)+1))
	if pin == "" || err != nil || len(raw) > 64<<10 {
		t.Fatal("invalid presentation")
	}
	actual := fmt.Sprintf("%x", sha256.Sum256(raw))
	result := "invalid"
	if actual == pin {
		result = "unsupported-preview"
	}
	input := &portableInput{string(raw), pin}
	got := checkInput(reconciliationInput{portable: input}, readOnly, func() preview {
		t.Fatal("unexpected local inspection")
		return preview{}
	})
	if got.UnsupportedPreview != (actual == pin) || got.Exit != 6 || got.Assessment.Outcome != blocked ||
		!got.Assessment.InvalidatesApproval || got.Binding != (transition{}) || len(got.Targets) != 0 {
		t.Fatal("expected refusal without a binding")
	}
	fmt.Println("SF-29", result, actual)
}

func TestPortableAdmission(t *testing.T) {
	for _, tc := range portableCases {
		t.Run(tc.name, func(t *testing.T) {
			raw, err := os.ReadFile("../cli/testdata/sf30b/" + tc.name)
			if err != nil {
				t.Fatal(err)
			}
			wire := string(raw)
			r, _ := convergenceFixture(t)
			addDocs(t, &r)
			shown := r.inspect()
			unexpectedInspection := func() preview {
				t.Fatal("portable input reached local inspection")
				return preview{}
			}
			if shown.Assessment.Outcome != propose {
				t.Fatal("invalid control")
			}
			for _, input := range []struct {
				wire, pin string
				want      bool
			}{
				{wire, tc.pin, true},
				{wire + " ", tc.pin, false},
				{"", tc.pin, false},
				{wire, "", false},
			} {
				got := checkInput(reconciliationInput{portable: &portableInput{input.wire, input.pin}}, readOnly, unexpectedInspection)
				if got.UnsupportedPreview != input.want || got.Exit != 6 || got.Assessment.Outcome != blocked || got.Binding != (transition{}) || len(got.Targets) != 0 {
					t.Fatal("wrong refusal")
				}
			}
			if got := checkInput(reconciliationInput{portable: &portableInput{wire, tc.pin}}, approveFiles, unexpectedInspection); got.Exit != 6 || got.UnsupportedPreview {
				t.Fatal("approval path earned preview credit")
			}
			mixed := checkInput(reconciliationInput{local: &shown.Binding, portable: &portableInput{wire, tc.pin}}, readOnly, unexpectedInspection)
			if mixed.UnsupportedPreview || mixed.Exit == 0 {
				t.Fatal("mixed authority")
			}
			if after := r.inspect(); after.Binding != shown.Binding || after.Assessment.Outcome != propose {
				t.Fatal("local projection changed")
			}
		})
	}
}
