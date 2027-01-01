package transaction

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
	var a authority
	got := a.run(admissionInput{portable: input}, false)
	if (actual == pin && got != unsupportedPreview) || (actual != pin && got != unsafe) || a.busy || a.approvals != nil {
		t.Fatal("expected refusal before reservation")
	}
	fmt.Println("SF-28", result, actual)
}

func TestPortableAdmission(t *testing.T) {
	for _, tc := range portableCases {
		t.Run(tc.name, func(t *testing.T) {
			raw, err := os.ReadFile("../cli/testdata/sf30b/" + tc.name)
			if err != nil {
				t.Fatal(err)
			}
			wire := string(raw)
			a, d, id := setup(t)
			for _, input := range []struct {
				wire, pin string
				want      outcome
			}{
				{wire, tc.pin, unsupportedPreview},
				{wire + " ", tc.pin, unsafe},
				{"", tc.pin, unsafe},
				{wire, "", unsafe},
			} {
				got := a.run(admissionInput{portable: &portableInput{input.wire, input.pin}}, false)
				if got != input.want {
					t.Fatalf("got %v want %v", got, input.want)
				}
			}
			if a.run(admissionInput{portable: &portableInput{wire, tc.pin}}, true) != unsafe {
				t.Fatal("apply path earned preview credit")
			}
			if a.run(admissionInput{id: id, portable: &portableInput{wire, tc.pin}}, false) != unsafe {
				t.Fatal("mixed authority")
			}
			if a.busy || len(a.approvals) != 1 || d.inspected != 0 || d.entries != 0 || d.outsideReads != 0 {
				t.Fatal("writer touched before refusal")
			}
			if a.admit(id) != admitted || d.entries != 1 {
				t.Fatal("legacy admission lost")
			}
		})
	}
}
