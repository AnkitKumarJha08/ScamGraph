
export default function Header({
    user,
    onLogout
}) {

    return (

        <header className="topbar">

            <a href="/" className="brand">

                <span className="brand-mark">
                    S
                </span>

                ScamGraph

            </a>

            <span className="tagline">
                Community-powered scam intelligence
            </span>

            {user && (

                <div className="account">

                    <span>
                        {user.name} · {user.role}
                    </span>

                    <button
                        className="button button-outline"
                        onClick={onLogout}
                    >
                        Log out
                    </button>

                </div>

            )}

        </header>
    );
}
