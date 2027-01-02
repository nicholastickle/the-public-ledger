import HeroSection from './components/hero/HeroSection';
import DepartureBoardSection from './components/board/DepartureBoardSection';
import RegulationBoardSection from './components/board/RegulationBoardSection';
import Footer from './components/navigation/Footer';
import { BillVotesProvider } from './lib/BillVotesContext';
import { fetchAllBills, fetchAllRegulations } from './lib/api';

export default async function Home() {
  const [bills, regulations] = await Promise.all([
    fetchAllBills({ status: 'active' }),
    fetchAllRegulations(),
  ]);

  return (
    <>
      <main>
        <BillVotesProvider>
          <HeroSection bills={bills} regulations={regulations} />
          <DepartureBoardSection bills={bills} />
        </BillVotesProvider>
        <RegulationBoardSection regulations={regulations} />
      </main>
      <Footer />
    </>
  );
}
