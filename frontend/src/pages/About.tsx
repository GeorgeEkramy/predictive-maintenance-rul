/** What each check learnt from, how well it did when measured, and what it cannot do. */
import { Card, PageHeader } from "../components/ui";
import { msg, t } from "../i18n";

const CHECKS = [
  {
    name: msg("Jet engine"),
    learnt: msg("709 simulated turbofan engines, each recorded until it failed (NASA C-MAPSS)."),
    measured: msg("On 707 engines it had not seen, its typical error was about 10 flights within the last 125. The range it showed held the true figure 73 times in 100."),
    limit: msg("The engines are simulated, under conditions the model knows. It cannot see further ahead than 125 flights: beyond that it only says at least that many."),
  },
  {
    name: msg("Machine fleet"),
    learnt: msg("A simulated fleet of 100 machines over one year (Microsoft Azure predictive maintenance data)."),
    measured: msg("On the months it had not seen, it warned before 174 of 177 component failures, a day or less ahead."),
    limit: msg("The data is simulated, and far tidier than a real factory. Expect weaker results on real machines."),
  },
  {
    name: msg("Machine tool"),
    learnt: msg("10,000 readings of a milling process (AI4I 2020)."),
    measured: msg("It caught 77 of 100 failures, and 93 of 100 alarms were real."),
    limit: msg("The data is synthetic. Sudden random failures cannot be foreseen from these readings."),
  },
  {
    name: msg("Hard disk"),
    learnt: msg("Daily health reports of hard disks in Backblaze's data centres, with a record of which ones failed."),
    measured: msg("On three months it had never seen, it warned about 84 of every 100 disks that went on to fail within a month. It also warned on about 5 of every 100 healthy reports."),
    limit: msg("These are data-centre disks, not laptop disks. Some disks fail with no warning, so keep a backup whatever it says."),
  },
  {
    name: msg("Bearing"),
    learnt: msg("Vibration recordings of healthy and damaged bearings from the Case Western Reserve University test rig."),
    measured: msg("On a damage size it had never seen, it told damaged from healthy at least 99 times in 100, and named the part about 2 times in 3. A second, physics-only rule flagged 35 of 36 damaged recordings and none of the healthy ones."),
    limit: msg("One test rig, with damage made on purpose. Real wear looks less clean."),
  },
  {
    name: msg("Any machine log"),
    learnt: msg("Nothing in advance: it learns from the healthy part of your own file."),
    measured: msg("On a metro train's air compressor it flagged all 6 recorded failures. For 4, the alarm was already on when they began, having started 7 minutes to 2 hours earlier. The other 2 it noticed late, by 20 minutes and by 30 hours."),
    limit: msg("It says that something changed, not what is broken. A change of load or season can set it off."),
  },
  {
    name: msg("Vibration level"),
    learnt: msg("Nothing: it looks your reading up in the limits published for ISO 20816-3, and ISO 10816-1 for small machines."),
    measured: msg("There is nothing to measure: the same reading always gives the same zone."),
    limit: msg("A general guide, not for pumps or piston machines. A level that keeps rising matters even inside a good zone."),
  },
  {
    name: msg("Replacement planner"),
    learnt: msg("Nothing in advance: it fits how long parts last to the record you upload, counting those still running."),
    measured: msg("On made-up records of 400 parts with a known answer, it recovered how they wear within 12% and how long they last within 5%."),
    limit: msg("It assumes new parts and old ones are alike and used the same way. With few failures the answer can move a lot."),
  },
];

export default function About() {
  return (
    <>
      <PageHeader title={t("How good is it")} subtitle={t("Measured results and limits. No check replaces an inspection by someone qualified.")} />
      <div className="grid gap-4 md:grid-cols-2">
        {CHECKS.map((check) => (
          <Card key={check.name} title={t(check.name)}>
            <dl className="space-y-2 text-sm">
              <div>
                <dt className="font-semibold">{t("Learnt from")}</dt>
                <dd>{t(check.learnt)}</dd>
              </div>
              <div>
                <dt className="font-semibold">{t("Measured")}</dt>
                <dd>{t(check.measured)}</dd>
              </div>
              <div>
                <dt className="font-semibold">{t("Limits")}</dt>
                <dd>{t(check.limit)}</dd>
              </div>
            </dl>
          </Card>
        ))}
      </div>
    </>
  );
}
